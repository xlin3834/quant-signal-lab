"""Background loops: local high-frequency ingest, hourly archive, daily reports."""
from __future__ import annotations

import os
import threading
import time
from datetime import datetime, timedelta, timezone

from workbench.datacenter.db import kv_get, kv_set, session, utc_now
from workbench.datacenter.ingest import ingest_realtime
from workbench.datacenter.oauth import connection_status
from workbench.datacenter.sync import run_daily, run_hourly

_STARTED = False
_LOCK = threading.Lock()
HF_SECONDS = 8
HOURLY_SECONDS = 3600
DAILY_SECONDS = 86400


def auto_enabled() -> bool:
    with session() as conn:
        value = kv_get(conn, "auto_sync", True)
    return bool(value)


def set_auto(enabled: bool) -> bool:
    with session() as conn:
        kv_set(conn, "auto_sync", bool(enabled))
    return bool(enabled)


def next_times() -> dict:
    now = datetime.now(timezone.utc)
    with session() as conn:
        last_hourly = kv_get(conn, "last_hourly_at") or kv_get(conn, "last_local_archive_at")
        last_daily = kv_get(conn, "last_daily_at")
        last_hf = kv_get(conn, "last_hf_at")
    def _next(last, seconds):
        if not last:
            return now.strftime("%Y-%m-%dT%H:%M:%SZ")
        try:
            stamp = datetime.strptime(last, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)
        except ValueError:
            return now.strftime("%Y-%m-%dT%H:%M:%SZ")
        nxt = stamp + timedelta(seconds=seconds)
        if nxt < now:
            nxt = now
        return nxt.strftime("%Y-%m-%dT%H:%M:%SZ")
    return {
        "next_hourly": _next(last_hourly, HOURLY_SECONDS),
        "next_daily": _next(last_daily, DAILY_SECONDS),
        "last_hourly": last_hourly,
        "last_daily": last_daily,
        "last_hf": last_hf,
        "next_sync": _next(last_hourly, HOURLY_SECONDS),
        "last_sync": last_hourly or last_hf,
    }


def _loop():
    last_hourly = 0.0
    last_daily = 0.0
    while True:
        try:
            ingest_realtime()
            with session() as conn:
                kv_set(conn, "last_hf_at", utc_now())
        except Exception:
            pass
        now = time.time()
        if auto_enabled() and now - last_hourly >= HOURLY_SECONDS:
            try:
                upload = bool(connection_status().get("connected"))
                run_hourly(upload=upload)
                last_hourly = now
            except Exception as exc:
                with session() as conn:
                    from workbench.datacenter.db import record_failure
                    record_failure(conn, "hourly", exc)
                last_hourly = now
        if auto_enabled() and now - last_daily >= DAILY_SECONDS:
            try:
                upload = bool(connection_status().get("connected"))
                run_daily(upload=upload)
                last_daily = now
            except Exception as exc:
                with session() as conn:
                    from workbench.datacenter.db import record_failure
                    record_failure(conn, "daily", exc)
                last_daily = now
        time.sleep(HF_SECONDS)


def start_background():
    global _STARTED
    if os.environ.get("QSL_DISABLE_DATACENTER") == "1":
        return False
    with _LOCK:
        if _STARTED:
            return True
        thread = threading.Thread(target=_loop, name="datacenter-loop", daemon=True)
        thread.start()
        _STARTED = True
        with session() as conn:
            if kv_get(conn, "auto_sync", None) is None:
                kv_set(conn, "auto_sync", True)
        return True
