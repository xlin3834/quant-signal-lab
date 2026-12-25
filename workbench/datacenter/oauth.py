"""Google OAuth 2.0 authorization-code flow. Tokens stay on the server."""
from __future__ import annotations

import json
import os
import secrets
import time
from pathlib import Path
from urllib.parse import urlencode

import requests

from workbench.datacenter.config import DRIVE_SCOPE, OAUTH_AUTH, OAUTH_TOKEN, oauth_client, oauth_configured
from workbench.datacenter.paths import oauth_state_path, token_path
from workbench.datacenter.secrets import public_oauth_status, redact


class OAuthError(ValueError):
    """OAuth is not configured or the token exchange failed."""


def _write_private(path: Path, payload: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    os.chmod(tmp, 0o600)
    tmp.replace(path)
    os.chmod(path, 0o600)


def load_token() -> dict | None:
    path = token_path()
    if not path.is_file():
        return None
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None
    return payload if isinstance(payload, dict) else None


def save_token(payload: dict) -> None:
    allowed = {
        "access_token", "refresh_token", "token_type", "expiry", "scope", "account",
    }
    clean = {key: payload[key] for key in allowed if key in payload}
    if "refresh_token" not in clean:
        previous = load_token() or {}
        if previous.get("refresh_token"):
            clean["refresh_token"] = previous["refresh_token"]
    _write_private(token_path(), clean)


def clear_token() -> None:
    path = token_path()
    if path.is_file():
        path.unlink()


def connection_status() -> dict:
    client = oauth_client()
    token = load_token()
    status = public_oauth_status(token)
    status.update({
        "oauth_configured": oauth_configured(),
        "client_id_set": bool(client["client_id"]),
        "redirect_uri_set": bool(client["redirect_uri"]),
        "redirect_uri": client["redirect_uri"] or None,
    })
    return status


def begin_auth() -> str:
    if not oauth_configured():
        raise OAuthError("尚未配置 GOOGLE_CLIENT_ID、GOOGLE_CLIENT_SECRET 和 GOOGLE_REDIRECT_URI。")
    client = oauth_client()
    state = secrets.token_urlsafe(24)
    _write_private(oauth_state_path(), {"state": state, "created": int(time.time())})
    query = urlencode({
        "client_id": client["client_id"],
        "redirect_uri": client["redirect_uri"],
        "response_type": "code",
        "scope": DRIVE_SCOPE,
        "access_type": "offline",
        "prompt": "consent",
        "include_granted_scopes": "true",
        "state": state,
    })
    return f"{OAUTH_AUTH}?{query}"


def _check_state(state: str) -> None:
    path = oauth_state_path()
    if not path.is_file():
        raise OAuthError("授权状态已失效，请重新连接 Google Drive。")
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise OAuthError("授权状态无法读取。") from exc
    if not state or payload.get("state") != state:
        raise OAuthError("授权状态不匹配，已拒绝这次回调。")
    if int(time.time()) - int(payload.get("created") or 0) > 900:
        raise OAuthError("授权已超时，请重新连接。")
    path.unlink(missing_ok=True)


def finish_auth(code: str, state: str, http=None) -> dict:
    _check_state(state)
    if not code:
        raise OAuthError("Google 没有返回授权码。")
    client = oauth_client()
    http = http or requests
    try:
        response = http.post(OAUTH_TOKEN, data={
            "code": code,
            "client_id": client["client_id"],
            "client_secret": client["client_secret"],
            "redirect_uri": client["redirect_uri"],
            "grant_type": "authorization_code",
        }, timeout=20)
        payload = response.json()
    except (requests.RequestException, ValueError) as exc:
        raise OAuthError(f"交换授权码失败：{type(exc).__name__}") from exc
    if response.status_code != 200 or not payload.get("access_token"):
        raise OAuthError("Google 拒绝了授权码交换。请核对重定向 URI 和客户端配置。")
    token = {
        "access_token": payload["access_token"],
        "refresh_token": payload.get("refresh_token"),
        "token_type": payload.get("token_type") or "Bearer",
        "expiry": int(time.time()) + int(payload.get("expires_in") or 3600) - 60,
        "scope": payload.get("scope") or DRIVE_SCOPE,
    }
    token["account"] = _account_email(token["access_token"], http)
    save_token(token)
    return connection_status()


def _account_email(access_token: str, http) -> str | None:
    try:
        response = http.get(
            "https://www.googleapis.com/drive/v3/about",
            params={"fields": "user(emailAddress,displayName)"},
            headers={"Authorization": f"Bearer {access_token}"},
            timeout=15,
        )
        if response.status_code != 200:
            return None
        user = (response.json() or {}).get("user") or {}
        return user.get("emailAddress") or user.get("displayName")
    except (requests.RequestException, ValueError):
        return None


def refresh_access_token(http=None) -> str:
    token = load_token()
    if not token:
        raise OAuthError("Google Drive 尚未授权。")
    if token.get("access_token") and int(token.get("expiry") or 0) > time.time():
        return token["access_token"]
    refresh = token.get("refresh_token")
    if not refresh:
        raise OAuthError("没有可用的刷新令牌，请重新连接 Google Drive。")
    client = oauth_client()
    http = http or requests
    try:
        response = http.post(OAUTH_TOKEN, data={
            "client_id": client["client_id"],
            "client_secret": client["client_secret"],
            "refresh_token": refresh,
            "grant_type": "refresh_token",
        }, timeout=20)
        payload = response.json()
    except (requests.RequestException, ValueError) as exc:
        raise OAuthError(f"刷新访问令牌失败：{type(exc).__name__}") from exc
    if response.status_code != 200 or not payload.get("access_token"):
        raise OAuthError("刷新访问令牌被拒绝，请重新连接 Google Drive。")
    token["access_token"] = payload["access_token"]
    token["expiry"] = int(time.time()) + int(payload.get("expires_in") or 3600) - 60
    if payload.get("scope"):
        token["scope"] = payload["scope"]
    save_token(token)
    return token["access_token"]


def safe_error(exc: Exception) -> str:
    return redact(str(exc))
