"""Incremental Drive sync: detect folders, skip duplicates, resume, retry, verify."""
from __future__ import annotations

from pathlib import Path

from workbench.datacenter.archive import build_daily_files, build_hourly_files
from workbench.datacenter.checksum import md5_file, sha256_file
from workbench.datacenter.config import ROOT_FOLDER_ID
from workbench.datacenter.db import (
    kv_get,
    kv_set,
    record_failure,
    session,
    upsert_index,
    utc_now,
)
from workbench.datacenter.drive import DriveClient, mime_for, safe_drive_error
from workbench.datacenter.folders import detect_category_folders, require_complete
from workbench.datacenter.ingest import ingest_hourly
from workbench.datacenter.oauth import OAuthError, connection_status
from workbench.datacenter.secrets import SecretBlocked, inspect_path


def detect_remote_folders(client: DriveClient, root_id: str = ROOT_FOLDER_ID) -> dict:
    children = client.list_children(root_id)
    detected = detect_category_folders(children)
    detected["root_id"] = root_id
    detected["listed"] = len(children)
    if client.create_folder_calls:
        detected["created"] = ["unexpected"]
    return detected


def _already_uploaded(conn, sha256: str) -> dict | None:
    row = conn.execute("SELECT * FROM sync_files WHERE sha256=? AND status='uploaded'", (sha256,)).fetchone()
    return dict(row) if row else None


def upload_one(client: DriveClient, conn, artifact: dict, folder_id: str, retries: int = 5) -> dict:
    path = Path(artifact["path"])
    inspect_path(path)
    sha = artifact.get("sha256") or sha256_file(path)
    existing = _already_uploaded(conn, sha)
    if existing:
        return {"status": "deduped", "sha256": sha, "drive_file_id": existing.get("drive_file_id"), "name": path.name}

    remote_same = client.find_by_name(folder_id, path.name)
    if remote_same and remote_same.get("md5Checksum") and remote_same["md5Checksum"].lower() == md5_file(path).lower():
        conn.execute(
            """INSERT OR REPLACE INTO sync_files(sha256, name, category, drive_file_id, md5, size, uploaded_at, status)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
            (sha, path.name, artifact["category"], remote_same["id"], remote_same.get("md5Checksum"),
             path.stat().st_size, utc_now(), "uploaded"),
        )
        return {"status": "deduped", "sha256": sha, "drive_file_id": remote_same["id"], "name": path.name}

    session_row = conn.execute("SELECT session_uri, bytes_sent FROM upload_sessions WHERE sha256=?", (sha,)).fetchone()
    last_error = None
    for attempt in range(1, retries + 1):
        try:
            uploaded = client.upload_resumable(
                path, folder_id, mime_for(path),
                existing_session=None if not session_row else session_row["session_uri"],
                bytes_sent=0 if not session_row else session_row["bytes_sent"],
            )
            file_id = uploaded.get("id")
            remote = client.get_file(file_id) if file_id else uploaded
            if not remote.get("md5Checksum") and uploaded.get("md5Checksum"):
                remote = uploaded
            client.verify_remote(path, remote)
            conn.execute("DELETE FROM upload_sessions WHERE sha256=?", (sha,))
            conn.execute(
                """INSERT OR REPLACE INTO sync_files(sha256, name, category, drive_file_id, md5, size, uploaded_at, status)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
                (sha, path.name, artifact["category"], file_id, remote.get("md5Checksum") or md5_file(path),
                 path.stat().st_size, utc_now(), "uploaded"),
            )
            return {"status": "uploaded", "sha256": sha, "drive_file_id": file_id, "name": path.name}
        except SecretBlocked:
            raise
        except Exception as exc:
            last_error = exc
            if getattr(exc, "session_uri", None):
                conn.execute(
                    "INSERT OR REPLACE INTO upload_sessions(sha256, session_uri, bytes_sent, updated_at) VALUES (?, ?, ?, ?)",
                    (sha, exc.session_uri, getattr(exc, "bytes_sent", 0), utc_now()),
                )
            if attempt < retries:
                client.sleeper(min(16, 2 ** (attempt - 1)))
                session_row = conn.execute(
                    "SELECT session_uri, bytes_sent FROM upload_sessions WHERE sha256=?", (sha,)
                ).fetchone()
                continue
    record_failure(conn, "upload", last_error, path.name, retries)
    conn.execute(
        """INSERT OR REPLACE INTO sync_files(sha256, name, category, drive_file_id, md5, size, uploaded_at, status)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
        (sha, path.name, artifact["category"], None, md5_file(path), path.stat().st_size, utc_now(), "failed"),
    )
    return {"status": "failed", "sha256": sha, "name": path.name, "error": safe_drive_error(last_error)}


def sync_artifacts(client: DriveClient, artifacts: list[dict], folders: dict) -> dict:
    uploaded = deduped = failed = 0
    results = []
    with session() as conn:
        for artifact in artifacts:
            category = artifact["category"]
            folder = folders.get(category)
            if not folder:
                record_failure(conn, "folder", f"缺少分类 {category}", artifact.get("name"))
                failed += 1
                continue
            try:
                result = upload_one(client, conn, artifact, folder["id"])
            except SecretBlocked as exc:
                record_failure(conn, "secret-filter", exc, artifact.get("name"))
                failed += 1
                results.append({"status": "blocked", "name": artifact.get("name"), "error": str(exc)})
                continue
            results.append(result)
            if result["status"] == "uploaded":
                uploaded += 1
            elif result["status"] == "deduped":
                deduped += 1
            else:
                failed += 1
            upsert_index(conn, {
                "exchange": artifact.get("exchange") or "",
                "symbol": artifact.get("symbol") or "",
                "timeframe": artifact.get("timeframe") or "",
                "dataset": artifact.get("dataset") or "",
                "start_ts": artifact.get("start_ts"),
                "end_ts": artifact.get("end_ts"),
                "completeness": artifact.get("completeness"),
                "row_count": artifact.get("row_count"),
                "gap_note": artifact.get("gap_note"),
                "sha256": artifact.get("sha256"),
                "local_path": str(artifact.get("path")),
                "drive_file_id": result.get("drive_file_id"),
                "drive_name": artifact.get("name"),
                "category": category,
            })
        kv_set(conn, "last_sync_at", utc_now())
        kv_set(conn, "last_sync_result", {
            "uploaded": uploaded, "deduped": deduped, "failed": failed, "files": len(artifacts),
        })
    return {"uploaded": uploaded, "deduped": deduped, "failed": failed, "results": results}


def run_hourly(client: DriveClient | None = None, upload: bool = True) -> dict:
    ingest = ingest_hourly()
    artifacts = build_hourly_files()
    payload = {"ingest": ingest, "artifacts": len(artifacts), "drive": None, "folders": None}
    if not upload:
        with session() as conn:
            kv_set(conn, "last_local_archive_at", utc_now())
            for artifact in artifacts:
                upsert_index(conn, {
                    "exchange": artifact.get("exchange") or "",
                    "symbol": artifact.get("symbol") or "",
                    "timeframe": artifact.get("timeframe") or "",
                    "dataset": artifact.get("dataset") or "",
                    "start_ts": artifact.get("start_ts"),
                    "end_ts": artifact.get("end_ts"),
                    "completeness": artifact.get("completeness"),
                    "row_count": artifact.get("row_count"),
                    "gap_note": artifact.get("gap_note"),
                    "sha256": artifact.get("sha256"),
                    "local_path": str(artifact.get("path")),
                    "category": artifact.get("category"),
                    "drive_name": artifact.get("name"),
                })
        return payload
    client = client or DriveClient()
    detected = detect_remote_folders(client)
    folders = require_complete(detected)
    payload["folders"] = {code: {"id": item["id"], "name": item["name"]} for code, item in folders.items()}
    payload["drive"] = sync_artifacts(client, artifacts, folders)
    with session() as conn:
        kv_set(conn, "detected_folders", payload["folders"])
        kv_set(conn, "last_hourly_at", utc_now())
    return payload


def run_daily(client: DriveClient | None = None, upload: bool = True) -> dict:
    artifacts = build_daily_files()
    payload = {"artifacts": len(artifacts), "drive": None}
    if not upload:
        return payload
    client = client or DriveClient()
    folders = require_complete(detect_remote_folders(client))
    payload["drive"] = sync_artifacts(client, artifacts, folders)
    with session() as conn:
        kv_set(conn, "last_daily_at", utc_now())
    return payload


def run_manual(client: DriveClient | None = None) -> dict:
    status = connection_status()
    upload = bool(status.get("connected"))
    hourly = run_hourly(client=client, upload=upload)
    daily = None
    with session() as conn:
        last_daily = kv_get(conn, "last_daily_at")
    # Manual sync always refreshes daily reports locally; upload only when Drive is connected.
    daily = run_daily(client=client, upload=upload)
    return {
        "ok": True,
        "drive_connected": upload,
        "hourly": hourly,
        "daily": daily,
        "note": None if upload else "Google Drive 尚未连接。本地入库和归档已执行，没有假装已经上传。",
        "last_daily_at": last_daily,
    }


def drive_usage(client: DriveClient, folders: dict) -> dict:
    files = 0
    size = 0
    for item in folders.values():
        for child in client.list_children(item["id"]):
            if child.get("mimeType") == "application/vnd.google-apps.folder":
                continue
            files += 1
            try:
                size += int(child.get("size") or 0)
            except (TypeError, ValueError):
                pass
    return {"file_count": files, "storage_bytes": size}
