"""Write Parquet, CSV, JSON, and Markdown archive files from local rows."""
from __future__ import annotations

import json
from pathlib import Path

import pandas as pd

from workbench.datacenter.checksum import sha256_file
from workbench.datacenter.paths import archive_dir
from workbench.datacenter.secrets import inspect_path


def _stamp_name(dataset, exchange, symbol, timeframe, start_ts, end_ts, suffix):
    start = start_ts or 0
    end = end_ts or 0
    safe_symbol = str(symbol).replace("/", "-")
    return f"{dataset}_{exchange}_{safe_symbol}_{timeframe}_{start}_{end}.{suffix}"


def write_table(rows: list[dict], dataset, exchange, symbol, timeframe, category, formats=("parquet", "csv")):
    if not rows:
        return []
    frame = pd.DataFrame(rows)
    time_col = next((col for col in ("ts", "bucket_ts", "fundingTime", "time") if col in frame.columns), None)
    if time_col:
        start_ts = int(frame[time_col].min())
        end_ts = int(frame[time_col].max())
    else:
        start_ts = None
        end_ts = None
    out = []
    folder = archive_dir() / category
    folder.mkdir(parents=True, exist_ok=True)
    for fmt in formats:
        name = _stamp_name(dataset, exchange, symbol, timeframe, start_ts, end_ts, fmt)
        path = folder / name
        if fmt == "parquet":
            frame.to_parquet(path, index=False)
        elif fmt == "csv":
            frame.to_csv(path, index=False)
        elif fmt == "json":
            path.write_text(json.dumps(rows, ensure_ascii=False, indent=2), encoding="utf-8")
        else:
            raise ValueError(f"不支持的表格格式 {fmt}")
        inspect_path(path)
        out.append({
            "path": path,
            "name": name,
            "sha256": sha256_file(path),
            "size": path.stat().st_size,
            "start_ts": start_ts,
            "end_ts": end_ts,
            "row_count": len(rows),
            "format": fmt,
        })
    return out


def write_json(payload, name, category):
    folder = archive_dir() / category
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / name
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    inspect_path(path)
    return {
        "path": path, "name": name, "sha256": sha256_file(path), "size": path.stat().st_size,
        "start_ts": None, "end_ts": None, "row_count": 1, "format": "json",
    }


def write_markdown(text, name, category):
    folder = archive_dir() / category
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / name
    path.write_text(text, encoding="utf-8")
    inspect_path(path)
    return {
        "path": path, "name": name, "sha256": sha256_file(path), "size": path.stat().st_size,
        "start_ts": None, "end_ts": None, "row_count": 1, "format": "md",
    }


def rows_from_query(conn, sql, params=()):
    return [dict(row) for row in conn.execute(sql, params).fetchall()]
