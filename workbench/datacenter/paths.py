"""Local paths. Tokens stay under the data directory, never in Drive or git."""
from __future__ import annotations

import os
from pathlib import Path

PACKAGE = Path(__file__).resolve().parents[1]


def data_dir() -> Path:
    override = os.environ.get("QSL_DATA_DIR", "").strip()
    path = Path(override) if override else PACKAGE / "data"
    path.mkdir(parents=True, exist_ok=True)
    return path


def db_path() -> Path:
    override = os.environ.get("QSL_DATACENTER_DB", "").strip()
    return Path(override) if override else data_dir() / "datacenter.sqlite3"


def token_path() -> Path:
    override = os.environ.get("QSL_GOOGLE_TOKEN_PATH", "").strip()
    return Path(override) if override else data_dir() / "secrets" / "google_oauth.json"


def archive_dir() -> Path:
    path = data_dir() / "archive"
    path.mkdir(parents=True, exist_ok=True)
    return path


def oauth_state_path() -> Path:
    return data_dir() / "secrets" / "oauth_state.json"
