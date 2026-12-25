"""Data-center checks. Drive calls are faked; live exchange pulls are separate."""
from __future__ import annotations

import json
import os
import tempfile
import unittest
from pathlib import Path
os.environ.setdefault("QSL_DISABLE_FEED", "1")
os.environ.setdefault("QSL_DISABLE_DATACENTER", "1")

from fastapi.testclient import TestClient

from workbench.datacenter.checksum import md5_file, sha256_file, verify_checksum
from workbench.datacenter.config import CATEGORY_SPECS
from workbench.datacenter.db import session
from workbench.datacenter.drive import DriveClient, DriveError
from workbench.datacenter.folders import FolderError, detect_category_folders, require_complete
from workbench.datacenter.secrets import SecretBlocked, inspect_bytes, inspect_path, public_oauth_status
from workbench.datacenter.sync import detect_remote_folders, sync_artifacts, upload_one
from workbench.server import create_app


def category_children(duplicate=False, drop=None):
    rows = []
    for spec in CATEGORY_SPECS:
        if spec["code"] == drop:
            continue
        rows.append({"id": spec["known_id"], "name": spec["name"], "mimeType": "application/vnd.google-apps.folder"})
    if duplicate:
        rows.append({"id": "dup-01", "name": "01 原始行情与历史K线", "mimeType": "application/vnd.google-apps.folder"})
    return rows


class FakeDrive:
    def __init__(self, children=None):
        self.children = children if children is not None else category_children()
        self.create_folder_calls = 0
        self.uploads = []
        self.fail_times = 0
        self.files = {}
        self.sleeper = lambda _seconds: None
        self.wrong_md5 = False
        self.listed = []

    def list_children(self, folder_id):
        self.listed.append(folder_id)
        if folder_id == "root":
            return list(self.children)
        return list(self.files.get(folder_id, []))

    def create_folder(self, *args, **kwargs):
        self.create_folder_calls += 1
        raise DriveError("数据中心禁止新建 Google Drive 目录。")

    def find_by_name(self, folder_id, name):
        for item in self.files.get(folder_id, []):
            if item["name"] == name:
                return item
        return None

    def upload_resumable(self, path, parent_id, mime, existing_session=None, bytes_sent=0):
        if self.fail_times > 0:
            self.fail_times -= 1
            raise DriveError("模拟上传失败")
        file_id = f"file-{len(self.uploads) + 1}"
        record = {
            "id": file_id,
            "name": Path(path).name,
            "md5Checksum": "deadbeef" if self.wrong_md5 else md5_file(Path(path)),
            "size": str(Path(path).stat().st_size),
            "parents": [parent_id],
        }
        self.uploads.append(record)
        self.files.setdefault(parent_id, []).append(record)
        return record

    def get_file(self, file_id):
        for items in self.files.values():
            for item in items:
                if item["id"] == file_id:
                    return item
        raise DriveError("missing")

    def verify_remote(self, path, remote):
        DriveClient.verify_remote(self, path, remote)


class FolderDetectTests(unittest.TestCase):
    def test_lists_ten_existing_folders_without_creating(self):
        detected = detect_category_folders(category_children())
        self.assertTrue(detected["complete"])
        self.assertEqual(detected["created"], [])
        self.assertEqual(len(detected["folders"]), 10)
        self.assertEqual(detected["folders"]["01"]["id"], CATEGORY_SPECS[0]["known_id"])
        require_complete(detected)

    def test_missing_folder_is_not_created(self):
        detected = detect_category_folders(category_children(drop="09"))
        self.assertFalse(detected["complete"])
        self.assertEqual(detected["missing"], ["09"])
        self.assertEqual(detected["created"], [])
        with self.assertRaises(FolderError):
            require_complete(detected)

    def test_duplicate_folder_stops_sync(self):
        with self.assertRaises(FolderError):
            detect_category_folders(category_children(duplicate=True))

    def test_drive_detect_never_calls_create(self):
        client = FakeDrive()
        detected = detect_remote_folders(client, "root")
        self.assertTrue(detected["complete"])
        self.assertEqual(client.create_folder_calls, 0)
        self.assertEqual(client.listed, ["root"])


class SecretFilterTests(unittest.TestCase):
    def test_rejects_token_json(self):
        with self.assertRaises(SecretBlocked):
            inspect_bytes("notes.json", b'{"refresh_token": "abc", "rows": 1}')

    def test_rejects_secret_filename(self):
        with self.assertRaises(SecretBlocked):
            inspect_bytes("google_oauth_token.json", b'{"ok": true}')

    def test_allows_market_json(self):
        inspect_bytes("candles_bitget_BTCUSDT_15m.json", b'{"close": 49374.9, "symbol": "BTCUSDT"}')

    def test_status_never_exposes_token_values(self):
        status = public_oauth_status({
            "access_token": "secret-access",
            "refresh_token": "secret-refresh",
            "account": "owner@example.com",
        })
        blob = json.dumps(status)
        self.assertNotIn("secret-access", blob)
        self.assertNotIn("secret-refresh", blob)
        self.assertTrue(status["connected"])
        self.assertTrue(status["has_refresh_token"])


class SyncTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        root = Path(self.tmp.name)
        os.environ["QSL_DATA_DIR"] = str(root)
        os.environ["QSL_DATACENTER_DB"] = str(root / "datacenter.sqlite3")
        self.folder = root / "archive"
        self.folder.mkdir()

    def tearDown(self):
        os.environ.pop("QSL_DATA_DIR", None)
        os.environ.pop("QSL_DATACENTER_DB", None)
        self.tmp.cleanup()

    def artifact(self, name="candles_bitget_BTCUSDT_15m.csv", text="ts,close\n1,49374.9\n"):
        path = self.folder / name
        path.write_text(text, encoding="utf-8")
        return {
            "path": path,
            "name": name,
            "sha256": sha256_file(path),
            "category": "01",
            "exchange": "bitget",
            "symbol": "BTCUSDT",
            "timeframe": "15m",
            "dataset": "candles",
            "row_count": 1,
            "start_ts": 1,
            "end_ts": 1,
            "completeness": 1.0,
        }

    def test_incremental_second_sync_dedupes_same_checksum(self):
        client = FakeDrive()
        folders = detect_category_folders(category_children())["folders"]
        first = sync_artifacts(client, [self.artifact()], folders)
        second = sync_artifacts(client, [self.artifact()], folders)
        self.assertEqual(first["uploaded"], 1)
        self.assertEqual(second["deduped"], 1)
        self.assertEqual(second["uploaded"], 0)
        self.assertEqual(len(client.uploads), 1)

    def test_retry_succeeds_after_transient_failure(self):
        client = FakeDrive()
        client.fail_times = 2
        folders = detect_category_folders(category_children())["folders"]
        with session() as conn:
            result = upload_one(client, conn, self.artifact(), folders["01"]["id"], retries=4)
        self.assertEqual(result["status"], "uploaded")
        self.assertEqual(len(client.uploads), 1)

    def test_checksum_mismatch_is_recorded_as_failure(self):
        client = FakeDrive()
        client.wrong_md5 = True
        folders = detect_category_folders(category_children())["folders"]
        with session() as conn:
            result = upload_one(client, conn, self.artifact(), folders["01"]["id"], retries=1)
        self.assertEqual(result["status"], "failed")
        self.assertIn("MD5", result["error"])

    def test_secret_file_is_blocked_before_upload(self):
        client = FakeDrive()
        folders = detect_category_folders(category_children())["folders"]
        artifact = self.artifact("leak.json", '{"refresh_token":"nope"}')
        result = sync_artifacts(client, [artifact], folders)
        self.assertEqual(result["failed"], 1)
        self.assertEqual(client.uploads, [])

    def test_local_checksum_roundtrip(self):
        artifact = self.artifact()
        verify_checksum(artifact["path"], artifact["sha256"], md5_file(artifact["path"]))
        with self.assertRaises(ValueError):
            verify_checksum(artifact["path"], "0" * 64)


class StatusApiTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        root = Path(self.tmp.name)
        os.environ["QSL_DATA_DIR"] = str(root)
        os.environ["QSL_DATACENTER_DB"] = str(root / "datacenter.sqlite3")
        os.environ["QSL_DISABLE_FEED"] = "1"
        os.environ["QSL_DISABLE_DATACENTER"] = "1"
        os.environ.pop("QSL_ADMIN_TOKEN", None)

    def tearDown(self):
        self.tmp.cleanup()

    def test_status_page_fields_and_no_token_leak(self):
        client = TestClient(create_app(), client=("127.0.0.1", 4500))
        response = client.get("/api/datacenter/status")
        self.assertEqual(response.status_code, 200)
        body = response.json()
        self.assertTrue(body["ok"])
        for key in ("drive", "sources", "coverage", "completeness", "file_count",
                    "storage_label", "last_sync_at", "next_sync_at", "failures", "auto_sync"):
            self.assertIn(key, body)
        blob = json.dumps(body)
        self.assertNotIn("refresh_token", blob)
        self.assertNotIn("access_token", blob)
        self.assertNotIn("client_secret", blob)

    def test_remote_sync_requires_admin_policy(self):
        remote = TestClient(create_app(), client=("203.0.113.9", 4501))
        denied = remote.post("/api/datacenter/sync")
        self.assertEqual(denied.status_code, 403)

    def test_index_mentions_datacenter_tab(self):
        client = TestClient(create_app())
        html = client.get("/").text
        self.assertIn("数据中心", html)


class LiveBitgetTests(unittest.TestCase):
    def test_live_public_futures_when_enabled(self):
        if os.environ.get("QSL_LIVE") != "1":
            self.skipTest("set QSL_LIVE=1 to pull real Bitget futures")
        from workbench.datacenter.ingest import (
            ingest_candles,
            ingest_funding,
            ingest_okx_liquidations,
            ingest_open_interest,
            ingest_orderbook,
            ingest_trades,
            probe_bitget_liquidations,
        )

        tmp = tempfile.TemporaryDirectory()
        os.environ["QSL_DATACENTER_DB"] = str(Path(tmp.name) / "live.sqlite3")
        try:
            with session() as conn:
                self.assertGreater(ingest_candles(conn, "BTCUSDT", "15m", 5), 0)
                close = conn.execute(
                    "SELECT close FROM candles WHERE symbol='BTCUSDT' ORDER BY ts DESC LIMIT 1"
                ).fetchone()["close"]
                self.assertGreater(close, 1000)
                self.assertLess(close, 1_000_000)
                self.assertGreater(ingest_trades(conn, "BTCUSDT", 5), 0)
                self.assertGreater(ingest_orderbook(conn, "BTCUSDT"), 0)
                self.assertGreater(ingest_open_interest(conn, "BTCUSDT"), 0)
                self.assertGreater(ingest_funding(conn, "BTCUSDT"), 0)
                ok, note = probe_bitget_liquidations()
                self.assertFalse(ok)
                self.assertIn("没有", note)
                written = ingest_okx_liquidations(conn, "BTCUSDT")
                self.assertGreaterEqual(written, 0)
                fake = conn.execute("SELECT COUNT(*) AS n FROM liquidations WHERE exchange='bitget'").fetchone()["n"]
                self.assertEqual(fake, 0)
        finally:
            os.environ.pop("QSL_DATACENTER_DB", None)
            tmp.cleanup()


if __name__ == "__main__":
    unittest.main()
