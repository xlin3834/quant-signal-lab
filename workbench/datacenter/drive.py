"""Google Drive API client with listing, resumable upload, retry, and checksums.

This client never creates folders. Callers must pass an existing parent id
discovered by listing the shared root.
"""
from __future__ import annotations

import json
import time
from pathlib import Path

import requests

from workbench.datacenter.checksum import sha256_file, verify_checksum
from workbench.datacenter.config import DRIVE_FILES, DRIVE_UPLOAD
from workbench.datacenter.oauth import OAuthError, refresh_access_token
from workbench.datacenter.secrets import SecretBlocked, inspect_path, redact

CHUNK = 256 * 1024
RETRYABLE = {408, 429, 500, 502, 503, 504}


class DriveError(ValueError):
    """A Drive API failure that can be shown after redaction."""


class DriveClient:
    def __init__(self, http=None, token_provider=None, sleeper=None):
        self.http = http or requests
        self.token_provider = token_provider or refresh_access_token
        self.sleeper = sleeper or time.sleep
        self.create_folder_calls = 0

    def _headers(self, extra=None):
        token = self.token_provider()
        headers = {"Authorization": f"Bearer {token}"}
        if extra:
            headers.update(extra)
        return headers

    def _request(self, method, url, *, retries=5, **kwargs):
        last_error = None
        for attempt in range(1, retries + 1):
            try:
                response = self.http.request(method, url, timeout=kwargs.pop("timeout", 30), **kwargs)
            except requests.RequestException as exc:
                last_error = DriveError(f"Drive 连接失败：{type(exc).__name__}")
                if attempt == retries:
                    raise last_error from exc
                self.sleeper(min(16, 2 ** (attempt - 1)))
                continue
            if response.status_code in RETRYABLE and attempt < retries:
                self.sleeper(min(16, 2 ** (attempt - 1)))
                continue
            return response
        raise last_error or DriveError("Drive 请求失败")

    def list_children(self, folder_id: str) -> list[dict]:
        items = []
        page = None
        while True:
            params = {
                "q": f"'{folder_id}' in parents and trashed = false",
                "fields": "nextPageToken, files(id, name, mimeType, size, md5Checksum, modifiedTime, parents)",
                "pageSize": 100,
                "supportsAllDrives": "true",
                "includeItemsFromAllDrives": "true",
            }
            if page:
                params["pageToken"] = page
            response = self._request("GET", DRIVE_FILES, headers=self._headers(), params=params)
            if response.status_code != 200:
                raise DriveError(f"列出 Drive 目录失败（HTTP {response.status_code}）")
            payload = response.json()
            items.extend(payload.get("files") or [])
            page = payload.get("nextPageToken")
            if not page:
                return items

    def get_file(self, file_id: str) -> dict:
        response = self._request(
            "GET",
            f"{DRIVE_FILES}/{file_id}",
            headers=self._headers(),
            params={"fields": "id, name, mimeType, size, md5Checksum, parents", "supportsAllDrives": "true"},
        )
        if response.status_code != 200:
            raise DriveError(f"读取 Drive 文件失败（HTTP {response.status_code}）")
        return response.json()

    def find_by_name(self, folder_id: str, name: str) -> dict | None:
        safe = name.replace("'", "\\'")
        params = {
            "q": f"'{folder_id}' in parents and name = '{safe}' and trashed = false",
            "fields": "files(id, name, mimeType, size, md5Checksum)",
            "pageSize": 10,
            "supportsAllDrives": "true",
            "includeItemsFromAllDrives": "true",
        }
        response = self._request("GET", DRIVE_FILES, headers=self._headers(), params=params)
        if response.status_code != 200:
            raise DriveError(f"按名称查找 Drive 文件失败（HTTP {response.status_code}）")
        files = response.json().get("files") or []
        return files[0] if files else None

    def create_folder(self, *_args, **_kwargs):
        self.create_folder_calls += 1
        raise DriveError("数据中心禁止新建 Google Drive 目录。")

    def upload_resumable(self, path: Path, parent_id: str, mime: str, existing_session=None, bytes_sent=0):
        inspect_path(path)
        size = path.stat().st_size
        sha = sha256_file(path)
        session_uri = existing_session
        if not session_uri:
            metadata = {"name": path.name, "parents": [parent_id]}
            response = self._request(
                "POST",
                DRIVE_UPLOAD,
                headers=self._headers({
                    "Content-Type": "application/json; charset=UTF-8",
                    "X-Upload-Content-Type": mime,
                    "X-Upload-Content-Length": str(size),
                }),
                params={"uploadType": "resumable", "supportsAllDrives": "true"},
                data=json.dumps(metadata),
            )
            if response.status_code not in (200, 201):
                raise DriveError(f"启动断点续传失败（HTTP {response.status_code}）")
            session_uri = response.headers.get("Location")
            if not session_uri:
                raise DriveError("Drive 没有返回续传地址")
            bytes_sent = 0
        offset = int(bytes_sent or 0)
        with path.open("rb") as handle:
            handle.seek(offset)
            while offset < size:
                chunk = handle.read(CHUNK)
                end = offset + len(chunk) - 1
                headers = self._headers({
                    "Content-Length": str(len(chunk)),
                    "Content-Range": f"bytes {offset}-{end}/{size}",
                })
                response = self._request("PUT", session_uri, headers=headers, data=chunk, timeout=60)
                if response.status_code in (200, 201):
                    body = response.json()
                    body["_sha256"] = sha
                    body["_session_uri"] = session_uri
                    body["_bytes_sent"] = size
                    return body
                if response.status_code == 308:
                    range_header = response.headers.get("Range") or response.headers.get("range")
                    if range_header and "-" in range_header:
                        offset = int(range_header.split("-")[-1]) + 1
                    else:
                        offset = end + 1
                    handle.seek(offset)
                    continue
                raise DriveError(f"续传失败（HTTP {response.status_code}）")
        # Final status query if the loop ended without 200.
        response = self._request(
            "PUT",
            session_uri,
            headers=self._headers({"Content-Range": f"bytes */{size}"}),
            timeout=30,
        )
        if response.status_code in (200, 201):
            body = response.json()
            body["_sha256"] = sha
            return body
        raise DriveError("断点续传未完成")

    def verify_remote(self, path: Path, remote: dict) -> None:
        md5 = remote.get("md5Checksum")
        verify_checksum(path, sha256_file(path), md5)
        if remote.get("size") not in (None, "") and int(remote["size"]) != path.stat().st_size:
            raise DriveError(f"Drive 文件大小与本地不一致：{path.name}")


def mime_for(path: Path) -> str:
    suffix = path.suffix.lower()
    return {
        ".parquet": "application/vnd.apache.parquet",
        ".csv": "text/csv",
        ".json": "application/json",
        ".md": "text/markdown",
        ".markdown": "text/markdown",
    }.get(suffix, "application/octet-stream")


def safe_drive_error(exc: Exception) -> str:
    if isinstance(exc, (DriveError, OAuthError, SecretBlocked, ValueError)):
        return redact(str(exc))
    return redact(type(exc).__name__)
