"""Public data-center status for the Chinese UI. Never includes tokens."""
from __future__ import annotations

from pathlib import Path

from workbench.datacenter.config import CATEGORY_SPECS, CORE_SYMBOLS, ROOT_FOLDER_ID, ROOT_FOLDER_URL
from workbench.datacenter.paths import archive_dir
from workbench.datacenter.db import (
    completeness_rate,
    coverage,
    file_stats,
    kv_get,
    recent_failures,
    session,
    sources,
)
from workbench.datacenter.oauth import connection_status
from workbench.datacenter.runtime import auto_enabled, next_times
from workbench.datacenter.sync import detect_remote_folders, drive_usage
from workbench.datacenter.drive import DriveClient


def _bytes(value):
    value = int(value or 0)
    if value >= 1024 ** 3:
        return f"{value / 1024 ** 3:.2f} GB"
    if value >= 1024 ** 2:
        return f"{value / 1024 ** 2:.2f} MB"
    if value >= 1024:
        return f"{value / 1024:.1f} KB"
    return f"{value} B"


def datacenter_status() -> dict:
    oauth = connection_status()
    folders = None
    drive_files = None
    drive_error = None
    if oauth.get("connected"):
        try:
            client = DriveClient()
            detected = detect_remote_folders(client)
            folders = detected
            if detected.get("complete"):
                drive_files = drive_usage(client, detected["folders"])
        except Exception as exc:
            drive_error = str(exc)
    with session() as conn:
        stats = file_stats(conn)
        cov = coverage(conn)
        rate = completeness_rate(conn)
        fails = recent_failures(conn)
        src = sources(conn)
        last_result = kv_get(conn, "last_sync_result")
        detected_cached = kv_get(conn, "detected_folders")
    times = next_times()
    local_files = [path for path in Path(archive_dir()).rglob("*") if path.is_file()]
    local_bytes = sum(path.stat().st_size for path in local_files)
    file_count = (drive_files or {}).get("file_count", len(local_files) or stats["indexed_files"])
    storage = (drive_files or {}).get("storage_bytes", local_bytes)
    connected_label = "已连接" if oauth.get("connected") else (
        "未配置 OAuth 客户端" if not oauth.get("oauth_configured") else "未授权"
    )
    return {
        "ok": True,
        "drive": {
            "status": connected_label,
            "connected": bool(oauth.get("connected")),
            "account": oauth.get("account"),
            "oauth_configured": oauth.get("oauth_configured"),
            "redirect_uri": oauth.get("redirect_uri"),
            "root_folder_id": ROOT_FOLDER_ID,
            "root_folder_url": ROOT_FOLDER_URL,
            "error": drive_error,
        },
        "folders": folders or {
            "cached": detected_cached,
            "expected": [{"code": item["code"], "name": item["name"]} for item in CATEGORY_SPECS],
            "complete": bool(detected_cached) and len(detected_cached) == 10,
        },
        "sources": src or [
            {"source": "bitget-usdt-m", "ok": 1, "detail": "工作台主行情：Bitget USDT 本位永续公开接口", "checked_at": None},
            {"source": "okx-liquidations", "ok": 0, "detail": "强平使用 OKX 公开接口，并单独标记交易所", "checked_at": None},
            {"source": "binance", "ok": 0, "detail": "不把币安接口当作当前主源", "checked_at": None},
        ],
        "coverage": cov,
        "symbols": list(CORE_SYMBOLS),
        "completeness": rate,
        "file_count": file_count,
        "storage_bytes": storage,
        "storage_label": _bytes(storage),
        "last_sync_at": times.get("last_sync"),
        "next_sync_at": times.get("next_sync"),
        "next_hourly": times.get("next_hourly"),
        "next_daily": times.get("next_daily"),
        "failures": fails,
        "auto_sync": auto_enabled(),
        "last_sync_result": last_result,
        "local_db": "实时高频数据保存在本地 SQLite，交易分析不依赖 Google Drive。",
        "render_note": "Render 免费网页空闲会休眠，休眠期间不能保证整点同步。本地磁盘在重新部署后可能清空。",
    }
