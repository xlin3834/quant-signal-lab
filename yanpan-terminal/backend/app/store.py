"""Load bundled snapshot + longer public history. Persist live cache under DATA_DIR."""
from __future__ import annotations

import csv
import json
import shutil
import sqlite3
import threading
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from .config import BUNDLED_DATA, DATA_DIR, EXCHANGES, SYMBOLS, TIMEFRAMES, TF_MS

_lock = threading.RLock()


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def ensure_data_dir() -> Path:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    for name in ("snapshot", "history"):
        dest = DATA_DIR / name
        src = BUNDLED_DATA / name
        if dest.resolve() == src.resolve():
            continue
        if not dest.exists() and src.exists():
            shutil.copytree(src, dest)
    (DATA_DIR / "runtime").mkdir(parents=True, exist_ok=True)
    return DATA_DIR


def _read_csv(path: Path) -> List[Dict[str, str]]:
    if not path.exists():
        return []
    with path.open(newline="") as f:
        return list(csv.DictReader(f))


def _read_json(path: Path) -> Any:
    if not path.exists():
        return None
    return json.loads(path.read_text())


def _f(v: Any) -> Optional[float]:
    if v is None or v == "":
        return None
    try:
        return float(v)
    except (TypeError, ValueError):
        return None


class MarketStore:
    def __init__(self) -> None:
        self.data_dir = ensure_data_dir()
        self.snapshot_dir = self.data_dir / "snapshot"
        if not self.snapshot_dir.exists():
            self.snapshot_dir = BUNDLED_DATA / "snapshot"
        self.history_dir = self.data_dir / "history"
        if not (self.history_dir / "klines.json").exists():
            self.history_dir = BUNDLED_DATA / "history"
        self.runtime_dir = self.data_dir / "runtime"
        self.runtime_dir.mkdir(parents=True, exist_ok=True)
        self.db_path = self.runtime_dir / "live_cache.sqlite"
        self.snapshot_klines: Dict[Tuple[str, str, str], List[Dict[str, Any]]] = defaultdict(list)
        self.history_klines: Dict[Tuple[str, str, str], List[Dict[str, Any]]] = defaultdict(list)
        self.live_klines: Dict[Tuple[str, str, str], List[Dict[str, Any]]] = defaultdict(list)
        self.orderbooks: Dict[Tuple[str, str], List[Dict[str, Any]]] = defaultdict(list)
        self.trades: Dict[Tuple[str, str], List[Dict[str, Any]]] = defaultdict(list)
        self.orderflow_snapshot: List[Dict[str, Any]] = []
        self.footprint_snapshot: List[Dict[str, Any]] = []
        self.cvd_snapshot: List[Dict[str, Any]] = []
        self.funding_snapshot: List[Dict[str, Any]] = []
        self.funding_history: List[Dict[str, Any]] = []
        self.oi_snapshot: List[Dict[str, Any]] = []
        self.ls_ratios: List[Dict[str, Any]] = []
        self.liquidations: List[Dict[str, Any]] = []
        self.liquidity_summary: List[Dict[str, Any]] = []
        self.defillama_stables: List[Dict[str, Any]] = []
        self.defillama_tvl: List[Dict[str, Any]] = []
        self.intel_sources: List[Dict[str, Any]] = []
        self.quality_report = ""
        self.data_index: Any = None
        self.history_report: Any = None
        self.live_tickers: Dict[Tuple[str, str], Dict[str, Any]] = {}
        self.live_oi: Dict[Tuple[str, str], Dict[str, Any]] = {}
        self.source_status: Dict[str, Dict[str, Any]] = {}
        self.snapshot_generated_at = "2026-12-25T01:38:09.927503+00:00"
        self.loaded_at = _now_iso()
        self.last_refresh_at: Optional[str] = None
        self.backtest_cache: Dict[str, Any] = {}
        self._init_db()
        self.reload()

    def _init_db(self) -> None:
        con = sqlite3.connect(self.db_path)
        con.execute(
            "CREATE TABLE IF NOT EXISTS kv (k TEXT PRIMARY KEY, v TEXT NOT NULL, updated_at TEXT NOT NULL)"
        )
        con.commit()
        con.close()

    def _kv_set(self, key: str, value: Any) -> None:
        con = sqlite3.connect(self.db_path)
        con.execute(
            "INSERT OR REPLACE INTO kv(k, v, updated_at) VALUES (?, ?, ?)",
            (key, json.dumps(value), _now_iso()),
        )
        con.commit()
        con.close()

    def _kv_get(self, key: str) -> Any:
        con = sqlite3.connect(self.db_path)
        row = con.execute("SELECT v FROM kv WHERE k=?", (key,)).fetchone()
        con.close()
        return json.loads(row[0]) if row else None

    def reload(self) -> None:
        with _lock:
            self._load_snapshot()
            self._load_history()
            cached = self._kv_get("live_bundle")
            if cached:
                self._apply_live_bundle(cached, persist=False)
            self.loaded_at = _now_iso()

    def _load_snapshot(self) -> None:
        meta = _read_json(self.snapshot_dir / "01" / "klines_metadata_2026-12-25.json") or {}
        self.snapshot_generated_at = meta.get("generated_at_utc") or self.snapshot_generated_at
        self.snapshot_klines.clear()
        for row in _read_csv(self.snapshot_dir / "01" / "futures_klines_consolidated_2026-12-25.csv"):
            key = (row["exchange"], row["symbol"], row["timeframe"])
            self.snapshot_klines[key].append({
                "exchange": row["exchange"],
                "symbol": row["symbol"],
                "timeframe": row["timeframe"],
                "open_time_ms": int(row["open_time_ms"]),
                "open": float(row["open"]),
                "high": float(row["high"]),
                "low": float(row["low"]),
                "close": float(row["close"]),
                "volume_base": float(row["volume_base"] or 0),
                "volume_quote": float(row["volume_quote"] or 0),
                "source": "drive_snapshot_2026-12-25",
            })
        for key in self.snapshot_klines:
            self.snapshot_klines[key].sort(key=lambda r: r["open_time_ms"])

        books = _read_json(self.snapshot_dir / "02" / "orderbook_l2_snapshots_2026-12-25.json") or []
        self.orderbooks.clear()
        for row in books:
            self.orderbooks[(row["exchange"], row["symbol"])].append(row)

        trades = _read_json(self.snapshot_dir / "02" / "recent_public_trades_2026-12-25.json") or []
        self.trades.clear()
        for row in trades:
            self.trades[(row["exchange"], row["symbol"])].append(row)

        self.orderflow_snapshot = _read_csv(self.snapshot_dir / "03" / "orderflow_summary_2026-12-25.csv")
        self.footprint_snapshot = _read_csv(self.snapshot_dir / "03" / "footprint_price_buckets_2026-12-25.csv")
        self.funding_snapshot = _read_csv(self.snapshot_dir / "04" / "funding_rates_history_2026-12-25.csv")
        self.oi_snapshot = _read_csv(self.snapshot_dir / "04" / "open_interest_and_basis_snapshot_2026-12-25.csv")
        self.ls_ratios = _read_csv(self.snapshot_dir / "04" / "long_short_ratios_2026-12-25.csv")
        self.liquidations = _read_csv(self.snapshot_dir / "05" / "public_liquidation_orders_2026-12-25.csv")
        self.liquidity_summary = _read_csv(self.snapshot_dir / "05" / "cex_dex_orderbook_liquidity_summary_2026-12-25.csv")
        self.defillama_stables = _read_json(self.snapshot_dir / "05" / "defillama_stablecoins_liquidity_2026-12-25.json") or []
        self.defillama_tvl = _read_csv(self.snapshot_dir / "05" / "defillama_protocols_tvl_2026-12-25.csv")
        self.intel_sources = _read_json(self.snapshot_dir / "08" / "crypto_intel_sources.json") or []
        qpath = self.snapshot_dir / "10" / "data_quality_report_2026-12-25.md"
        self.quality_report = qpath.read_text() if qpath.exists() else ""
        self.data_index = _read_json(self.snapshot_dir / "10" / "data_index.json")
        # CVD parquet is optional; reconstruct a short CVD from snapshot trades if parquet libs absent.
        self.cvd_snapshot = []

    def _load_history(self) -> None:
        self.history_klines.clear()
        rows = _read_json(self.history_dir / "klines.json") or []
        for row in rows:
            key = (row["exchange"], row["symbol"], row["timeframe"])
            item = dict(row)
            item["source"] = f"{row['exchange']}_public_history"
            self.history_klines[key].append(item)
        for key in self.history_klines:
            self.history_klines[key].sort(key=lambda r: r["open_time_ms"])
        self.funding_history = _read_json(self.history_dir / "funding.json") or []
        self.history_report = _read_json(self.history_dir / "fetch_report.json")

    def klines(self, exchange: str, symbol: str, timeframe: str, closed_only: bool = True) -> List[Dict[str, Any]]:
        key = (exchange, symbol, timeframe)
        merged: Dict[int, Dict[str, Any]] = {}
        for src in (self.history_klines.get(key, []), self.snapshot_klines.get(key, []), self.live_klines.get(key, [])):
            for row in src:
                merged[int(row["open_time_ms"])] = row
        rows = [merged[k] for k in sorted(merged)]
        if closed_only and rows:
            now_ms = int(datetime.now(timezone.utc).timestamp() * 1000)
            tf = TF_MS[timeframe]
            rows = [r for r in rows if int(r["open_time_ms"]) + tf <= now_ms]
        return rows

    def best_backtest_series(self, symbol: str, timeframe: str) -> Tuple[str, List[Dict[str, Any]], str]:
        """Prefer the longest real public history available for the symbol/timeframe."""
        best_ex = ""
        best_rows: List[Dict[str, Any]] = []
        for ex in EXCHANGES:
            rows = self.klines(ex, symbol, timeframe, closed_only=True)
            if len(rows) > len(best_rows):
                best_ex, best_rows = ex, rows
        source = f"{best_ex} public history + snapshot/live merge" if best_ex else "unavailable"
        return best_ex, best_rows, source

    def funding_for(self, exchange: str, symbol: str) -> List[Dict[str, Any]]:
        rows = [r for r in self.funding_history if r.get("exchange") == exchange and r.get("symbol") == symbol]
        if not rows:
            rows = [
                {
                    "exchange": r["exchange"],
                    "symbol": r["symbol"],
                    "funding_time_ms": int(r["funding_time_ms"]),
                    "funding_rate": float(r["funding_rate"]),
                }
                for r in self.funding_snapshot
                if r["exchange"] == exchange and r["symbol"] == symbol
            ]
        rows.sort(key=lambda r: int(r["funding_time_ms"]))
        return rows

    def apply_live_bundle(self, bundle: Dict[str, Any]) -> None:
        with _lock:
            self._apply_live_bundle(bundle, persist=True)

    def _apply_live_bundle(self, bundle: Dict[str, Any], persist: bool) -> None:
        self.last_refresh_at = bundle.get("refreshed_at")
        self.source_status = bundle.get("source_status") or {}
        for item in bundle.get("klines") or []:
            key = (item["exchange"], item["symbol"], item["timeframe"])
            self.live_klines[key] = item["rows"]
        for item in bundle.get("tickers") or []:
            self.live_tickers[(item["exchange"], item["symbol"])] = item
        for item in bundle.get("orderbooks") or []:
            self.orderbooks[(item["exchange"], item["symbol"])] = item["levels"]
        for item in bundle.get("trades") or []:
            self.trades[(item["exchange"], item["symbol"])] = item["rows"]
        for item in bundle.get("oi") or []:
            self.live_oi[(item["exchange"], item["symbol"])] = item
        if persist:
            self._kv_set("live_bundle", bundle)
            self.backtest_cache.clear()

    def ticker(self, exchange: str, symbol: str) -> Optional[Dict[str, Any]]:
        live = self.live_tickers.get((exchange, symbol))
        if live:
            return live
        rows = self.klines(exchange, symbol, "1h", closed_only=True)
        if not rows:
            return None
        last = rows[-1]
        prev = rows[-25] if len(rows) >= 25 else rows[0]
        chg = (last["close"] - prev["close"]) / prev["close"] * 100.0 if prev["close"] else None
        return {
            "exchange": exchange,
            "symbol": symbol,
            "last": last["close"],
            "change_pct": chg,
            "change_basis": "24h closed 1h bars",
            "source": last.get("source"),
            "asof_ms": last["open_time_ms"],
            "stale": True,
        }


STORE: Optional[MarketStore] = None


def get_store() -> MarketStore:
    global STORE
    if STORE is None:
        STORE = MarketStore()
    return STORE
