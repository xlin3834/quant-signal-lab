"""Refuse to archive credentials. Scan names and payloads before any upload."""
from __future__ import annotations

import json
import re
from pathlib import Path

FORBIDDEN_NAME = re.compile(
    r"(api[_-]?key|api[_-]?secret|secret[_-]?key|passphrase|private[_-]?key|"
    r"access[_-]?token|refresh[_-]?token|client[_-]?secret|mnemonic|seed[_-]?phrase|"
    r"wallet[_-]?key|oauth|credential|\.env$|id_rsa)",
    re.IGNORECASE,
)
FORBIDDEN_TEXT = re.compile(
    r"(-----BEGIN (?:RSA |OPENSSH |EC )?PRIVATE KEY-----|"
    r"\"(?:access_token|refresh_token|client_secret|api_secret|private_key)\"\s*:|"
    r"(?:api[_-]?key|api[_-]?secret|private[_-]?key|refresh[_-]?token)\s*[:=]\s*\S+)",
    re.IGNORECASE,
)
TOKEN_KEYS = {
    "access_token", "refresh_token", "client_secret", "client_id", "api_key",
    "api_secret", "secret_key", "passphrase", "private_key", "mnemonic",
    "authorization", "id_token",
}


class SecretBlocked(ValueError):
    """The payload looks like a credential and must not be archived."""


def redact(text: str) -> str:
    if not text:
        return ""
    cleaned = FORBIDDEN_TEXT.sub("[已屏蔽凭证]", str(text))
    cleaned = re.sub(r"(Bearer\s+)[A-Za-z0-9._\-]+", r"\1[已屏蔽]", cleaned, flags=re.I)
    cleaned = re.sub(r"(ya29\.)[A-Za-z0-9._\-]+", r"\1[已屏蔽]", cleaned)
    return cleaned[:800]


def _walk_keys(value, found):
    if isinstance(value, dict):
        for key, item in value.items():
            if str(key).lower() in TOKEN_KEYS:
                found.append(str(key))
            _walk_keys(item, found)
    elif isinstance(value, (list, tuple)):
        for item in value:
            _walk_keys(item, found)


def inspect_bytes(name: str, payload: bytes) -> None:
    if FORBIDDEN_NAME.search(name or ""):
        raise SecretBlocked(f"文件名含有凭证相关字样，已拒绝归档：{name}")
    sample = payload[: 512_000]
    try:
        text = sample.decode("utf-8")
    except UnicodeDecodeError:
        text = sample.decode("utf-8", errors="ignore")
    if FORBIDDEN_TEXT.search(text):
        raise SecretBlocked(f"文件内容含有凭证，已拒绝归档：{name}")
    stripped = text.lstrip()
    if stripped.startswith("{") or stripped.startswith("["):
        try:
            parsed = json.loads(text)
        except json.JSONDecodeError:
            parsed = None
        if parsed is not None:
            found = []
            _walk_keys(parsed, found)
            if found:
                raise SecretBlocked(f"JSON 含有凭证字段 {found[0]}，已拒绝归档：{name}")


def inspect_path(path: Path) -> None:
    inspect_bytes(path.name, path.read_bytes())


def public_oauth_status(token: dict | None) -> dict:
    """Status for the UI. Never includes token values."""
    if not token:
        return {"connected": False, "account": None, "has_refresh_token": False}
    return {
        "connected": bool(token.get("refresh_token") or token.get("access_token")),
        "account": token.get("account") or None,
        "has_refresh_token": bool(token.get("refresh_token")),
        "scope": token.get("scope") or "",
        "expiry": token.get("expiry") or None,
    }
