"""SHA-256 and MD5 helpers for archive files."""
from __future__ import annotations

import hashlib
from pathlib import Path


def sha256_bytes(payload: bytes) -> str:
    return hashlib.sha256(payload).hexdigest()


def md5_bytes(payload: bytes) -> str:
    return hashlib.md5(payload).hexdigest()


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def md5_file(path: Path) -> str:
    digest = hashlib.md5()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def verify_checksum(path: Path, expected_sha256: str, remote_md5: str | None = None) -> None:
    actual = sha256_file(path)
    if actual != expected_sha256:
        raise ValueError(f"本地 SHA-256 与索引不一致：{path.name}")
    if remote_md5:
        local_md5 = md5_file(path)
        if local_md5.lower() != remote_md5.lower():
            raise ValueError(f"Drive MD5 与本地文件不一致：{path.name}")
