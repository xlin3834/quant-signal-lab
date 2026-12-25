"""Local SQLite store for high-frequency market data, the archive index, and sync state.

Trading analysis reads this database. Google Drive is not queried for live quotes.
"""
from __future__ import annotations

import json
import sqlite3
import time
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path

from workbench.datacenter.paths import db_path

SCHEMA = """
CREATE TABLE IF NOT EXISTS candles (
    exchange TEXT NOT NULL,
    symbol TEXT NOT NULL,
    timeframe TEXT NOT NULL,
    ts INTEGER NOT NULL,
    open REAL NOT NULL,
    high REAL NOT NULL,
    low REAL NOT NULL,
    close REAL NOT NULL,
    volume REAL NOT NULL,
    quote_volume REAL NOT NULL,
    PRIMARY KEY (exchange, symbol, timeframe, ts)
);
CREATE TABLE IF NOT EXISTS trades (
    exchange TEXT NOT NULL,
    symbol TEXT NOT NULL,
    trade_id TEXT NOT NULL,
    ts INTEGER NOT NULL,
    price REAL NOT NULL,
    size REAL NOT NULL,
    side TEXT NOT NULL,
    PRIMARY KEY (exchange, symbol, trade_id)
);
CREATE TABLE IF NOT EXISTS orderbook (
    exchange TEXT NOT NULL,
    symbol TEXT NOT NULL,
    ts INTEGER NOT NULL,
    bids TEXT NOT NULL,
    asks TEXT NOT NULL,
    PRIMARY KEY (exchange, symbol, ts)
);
CREATE TABLE IF NOT EXISTS orderflow (
    exchange TEXT NOT NULL,
    symbol TEXT NOT NULL,
    bucket_ts INTEGER NOT NULL,
    buy_volume REAL NOT NULL,
    sell_volume REAL NOT NULL,
    buy_count INTEGER NOT NULL,
    sell_count INTEGER NOT NULL,
    delta REAL NOT NULL,
    PRIMARY KEY (exchange, symbol, bucket_ts)
);
CREATE TABLE IF NOT EXISTS footprint (
    exchange TEXT NOT NULL,
    symbol TEXT NOT NULL,
    bucket_ts INTEGER NOT NULL,
    price REAL NOT NULL,
    buy_volume REAL NOT NULL,
    sell_volume REAL NOT NULL,
    PRIMARY KEY (exchange, symbol, bucket_ts, price)
);
CREATE TABLE IF NOT EXISTS open_interest (
    exchange TEXT NOT NULL,
    symbol TEXT NOT NULL,
    ts INTEGER NOT NULL,
    size REAL NOT NULL,
    PRIMARY KEY (exchange, symbol, ts)
);
CREATE TABLE IF NOT EXISTS funding (
    exchange TEXT NOT NULL,
    symbol TEXT NOT NULL,
    ts INTEGER NOT NULL,
    rate REAL NOT NULL,
    kind TEXT NOT NULL,
    PRIMARY KEY (exchange, symbol, ts, kind)
);
CREATE TABLE IF NOT EXISTS liquidations (
    exchange TEXT NOT NULL,
    symbol TEXT NOT NULL,
    ts INTEGER NOT NULL,
    side TEXT NOT NULL,
    pos_side TEXT NOT NULL,
    price REAL NOT NULL,
    size REAL NOT NULL,
    PRIMARY KEY (exchange, symbol, ts, side, price, size)
);
CREATE TABLE IF NOT EXISTS liquidity (
    exchange TEXT NOT NULL,
    symbol TEXT NOT NULL,
    ts INTEGER NOT NULL,
    bid REAL,
    ask REAL,
    spread REAL,
    bid_depth REAL,
    ask_depth REAL,
    PRIMARY KEY (exchange, symbol, ts)
);
CREATE TABLE IF NOT EXISTS data_index (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    exchange TEXT NOT NULL,
    symbol TEXT NOT NULL,
    timeframe TEXT NOT NULL,
    dataset TEXT NOT NULL,
    start_ts INTEGER,
    end_ts INTEGER,
    updated_at TEXT NOT NULL,
    completeness REAL,
    row_count INTEGER,
    gap_note TEXT,
    sha256 TEXT,
    local_path TEXT,
    drive_file_id TEXT,
    drive_name TEXT,
    category TEXT
);
CREATE TABLE IF NOT EXISTS sync_files (
    sha256 TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    category TEXT NOT NULL,
    drive_file_id TEXT,
    md5 TEXT,
    size INTEGER,
    uploaded_at TEXT,
    status TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS upload_sessions (
    sha256 TEXT PRIMARY KEY,
    session_uri TEXT NOT NULL,
    bytes_sent INTEGER NOT NULL,
    updated_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS sync_failures (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    at TEXT NOT NULL,
    stage TEXT NOT NULL,
    target TEXT,
    error TEXT NOT NULL,
    attempts INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS kv (
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS source_status (
    source TEXT PRIMARY KEY,
    ok INTEGER NOT NULL,
    detail TEXT,
    checked_at TEXT NOT NULL
);
"""


def utc_now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def connect(path: Path | None = None) -> sqlite3.Connection:
    target = Path(path) if path else db_path()
    target.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(target, timeout=15)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA foreign_keys=ON")
    conn.executescript(SCHEMA)
    return conn


@contextmanager
def session(path: Path | None = None):
    conn = connect(path)
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def kv_get(conn, key, default=None):
    row = conn.execute("SELECT value FROM kv WHERE key=?", (key,)).fetchone()
    if not row:
        return default
    try:
        return json.loads(row["value"])
    except json.JSONDecodeError:
        return row["value"]


def kv_set(conn, key, value):
    conn.execute(
        "INSERT OR REPLACE INTO kv(key, value) VALUES (?, ?)",
        (key, json.dumps(value, ensure_ascii=False)),
    )


def record_failure(conn, stage, error, target=None, attempts=1):
    from workbench.datacenter.secrets import redact

    conn.execute(
        "INSERT INTO sync_failures(at, stage, target, error, attempts) VALUES (?, ?, ?, ?, ?)",
        (utc_now(), stage, target, redact(str(error)), int(attempts)),
    )


def set_source(conn, source, ok, detail):
    from workbench.datacenter.secrets import redact

    conn.execute(
        "INSERT OR REPLACE INTO source_status(source, ok, detail, checked_at) VALUES (?, ?, ?, ?)",
        (source, 1 if ok else 0, redact(detail or ""), utc_now()),
    )


def upsert_index(conn, row: dict):
    conn.execute(
        """INSERT INTO data_index(
            exchange, symbol, timeframe, dataset, start_ts, end_ts, updated_at,
            completeness, row_count, gap_note, sha256, local_path, drive_file_id,
            drive_name, category
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
        (
            row["exchange"], row["symbol"], row["timeframe"], row["dataset"],
            row.get("start_ts"), row.get("end_ts"), row.get("updated_at") or utc_now(),
            row.get("completeness"), row.get("row_count"), row.get("gap_note"),
            row.get("sha256"), row.get("local_path"), row.get("drive_file_id"),
            row.get("drive_name"), row.get("category"),
        ),
    )


def coverage(conn) -> dict:
    datasets = {}
    queries = {
        "candles": "SELECT exchange, symbol, timeframe, MIN(ts), MAX(ts), COUNT(*) FROM candles GROUP BY 1,2,3",
        "trades": "SELECT exchange, symbol, 'tick', MIN(ts), MAX(ts), COUNT(*) FROM trades GROUP BY 1,2",
        "orderflow": "SELECT exchange, symbol, '1m', MIN(bucket_ts), MAX(bucket_ts), COUNT(*) FROM orderflow GROUP BY 1,2",
        "open_interest": "SELECT exchange, symbol, 'snapshot', MIN(ts), MAX(ts), COUNT(*) FROM open_interest GROUP BY 1,2",
        "funding": "SELECT exchange, symbol, kind, MIN(ts), MAX(ts), COUNT(*) FROM funding GROUP BY 1,2,3",
        "liquidations": "SELECT exchange, symbol, 'event', MIN(ts), MAX(ts), COUNT(*) FROM liquidations GROUP BY 1,2",
        "liquidity": "SELECT exchange, symbol, 'snapshot', MIN(ts), MAX(ts), COUNT(*) FROM liquidity GROUP BY 1,2",
    }
    for name, sql in queries.items():
        rows = []
        for item in conn.execute(sql):
            rows.append({
                "exchange": item[0], "symbol": item[1], "timeframe": item[2],
                "start_ts": item[3], "end_ts": item[4], "rows": item[5],
            })
        datasets[name] = rows
    return datasets


def completeness_rate(conn) -> float | None:
    rows = conn.execute(
        "SELECT completeness FROM data_index WHERE completeness IS NOT NULL ORDER BY id DESC LIMIT 200"
    ).fetchall()
    if not rows:
        return None
    values = [float(row["completeness"]) for row in rows if row["completeness"] is not None]
    if not values:
        return None
    return round(sum(values) / len(values), 4)


def file_stats(conn) -> dict:
    uploaded = conn.execute(
        "SELECT COUNT(*) AS n, COALESCE(SUM(size), 0) AS bytes FROM sync_files WHERE status='uploaded'"
    ).fetchone()
    local_files = conn.execute("SELECT COUNT(*) AS n FROM data_index WHERE local_path IS NOT NULL").fetchone()
    return {
        "uploaded_files": int(uploaded["n"]),
        "uploaded_bytes": int(uploaded["bytes"]),
        "indexed_files": int(local_files["n"]),
    }


def recent_failures(conn, limit=20):
    rows = conn.execute(
        "SELECT at, stage, target, error, attempts FROM sync_failures ORDER BY id DESC LIMIT ?",
        (limit,),
    ).fetchall()
    return [dict(row) for row in rows]


def sources(conn):
    return [dict(row) for row in conn.execute("SELECT source, ok, detail, checked_at FROM source_status ORDER BY source")]


def now_ms() -> int:
    return int(time.time() * 1000)
