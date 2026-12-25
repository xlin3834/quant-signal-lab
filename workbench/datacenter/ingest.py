"""Pull real public futures data into the local SQLite store.

Bitget USDT-M is the primary source, matching the workbench. OKX public
liquidation orders are stored under exchange=okx. Bitget has no public
liquidation REST in this environment; that gap is recorded, not filled.
Simulated rows are never written.
"""
from __future__ import annotations

import time
from collections import defaultdict

import requests

from workbench.datacenter.config import BITGET_PRODUCT, CANDLE_INTERVALS, CORE_SYMBOLS
from workbench.datacenter.db import now_ms, session, set_source
from workbench.engine_path import PACKAGE  # noqa: F401
from market_data import MarketDataError, parse_candles, request_data
from swap_data import ROOT

OKX_LIQ = "https://www.okx.com/api/v5/public/liquidation-orders"
OKX_MAP = {
    "BTCUSDT": "BTC-USDT",
    "ETHUSDT": "ETH-USDT",
    "SOLUSDT": "SOL-USDT",
    "BNBUSDT": "BNB-USDT",
}


def _sleep_rate():
    time.sleep(0.12)


def ingest_candles(conn, symbol, interval, limit=200):
    rows = request_data(f"{ROOT}/candles", {
        "symbol": symbol, "productType": BITGET_PRODUCT,
        "granularity": interval, "limit": str(limit),
    })
    frame = parse_candles(rows)
    written = 0
    for item in frame.itertuples(index=False):
        ts = int(item.time.timestamp() * 1000)
        conn.execute(
            """INSERT OR REPLACE INTO candles(
                exchange, symbol, timeframe, ts, open, high, low, close, volume, quote_volume
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            ("bitget", symbol, interval, ts, float(item.open), float(item.high), float(item.low),
             float(item.close), float(item.volume), float(item.quote_volume)),
        )
        written += 1
    return written


def ingest_trades(conn, symbol, limit=100):
    rows = request_data(f"{ROOT}/fills", {
        "symbol": symbol, "productType": BITGET_PRODUCT, "limit": str(limit),
    })
    if not isinstance(rows, list):
        raise MarketDataError("Bitget 成交格式异常")
    written = 0
    for row in rows:
        trade_id = str(row.get("tradeId") or "")
        if not trade_id:
            continue
        side = str(row.get("side") or "").lower()
        conn.execute(
            """INSERT OR IGNORE INTO trades(exchange, symbol, trade_id, ts, price, size, side)
               VALUES (?, ?, ?, ?, ?, ?, ?)""",
            ("bitget", symbol, trade_id, int(row["ts"]), float(row["price"]), float(row["size"]), side),
        )
        written += 1
    _rebuild_orderflow(conn, symbol)
    return written


def ingest_history_trades(conn, symbol, limit=100):
    rows = request_data(f"{ROOT}/fills-history", {
        "symbol": symbol, "productType": BITGET_PRODUCT, "limit": str(limit),
    })
    if not isinstance(rows, list):
        raise MarketDataError("Bitget 历史成交格式异常")
    written = 0
    for row in rows:
        trade_id = str(row.get("tradeId") or "")
        if not trade_id:
            continue
        side = str(row.get("side") or "").lower()
        conn.execute(
            """INSERT OR IGNORE INTO trades(exchange, symbol, trade_id, ts, price, size, side)
               VALUES (?, ?, ?, ?, ?, ?, ?)""",
            ("bitget", symbol, trade_id, int(row["ts"]), float(row["price"]), float(row["size"]), side),
        )
        written += 1
    _rebuild_orderflow(conn, symbol)
    return written


def ingest_orderbook(conn, symbol, limit=15):
    payload = request_data(f"{ROOT}/merge-depth", {
        "symbol": symbol, "productType": BITGET_PRODUCT, "limit": str(limit),
    })
    if not isinstance(payload, dict):
        raise MarketDataError("Bitget 订单簿格式异常")
    ts = int(payload.get("ts") or now_ms())
    bids = payload.get("bids") or []
    asks = payload.get("asks") or []
    import json
    conn.execute(
        "INSERT OR REPLACE INTO orderbook(exchange, symbol, ts, bids, asks) VALUES (?, ?, ?, ?, ?)",
        ("bitget", symbol, ts, json.dumps(bids), json.dumps(asks)),
    )
    bid = float(bids[0][0]) if bids else None
    ask = float(asks[0][0]) if asks else None
    spread = (ask - bid) if bid is not None and ask is not None else None
    bid_depth = sum(float(level[1]) for level in bids[:limit])
    ask_depth = sum(float(level[1]) for level in asks[:limit])
    conn.execute(
        """INSERT OR REPLACE INTO liquidity(exchange, symbol, ts, bid, ask, spread, bid_depth, ask_depth)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
        ("bitget", symbol, ts, bid, ask, spread, bid_depth, ask_depth),
    )
    return 1


def ingest_open_interest(conn, symbol):
    payload = request_data(f"{ROOT}/open-interest", {
        "symbol": symbol, "productType": BITGET_PRODUCT,
    })
    rows = payload.get("openInterestList") if isinstance(payload, dict) else payload
    if not rows:
        raise MarketDataError("Bitget 未返回持仓量")
    ts = int((payload.get("ts") if isinstance(payload, dict) else None) or now_ms())
    size = float(rows[0]["size"])
    conn.execute(
        "INSERT OR REPLACE INTO open_interest(exchange, symbol, ts, size) VALUES (?, ?, ?, ?)",
        ("bitget", symbol, ts, size),
    )
    return 1


def ingest_funding(conn, symbol):
    current = request_data(f"{ROOT}/current-fund-rate", {
        "symbol": symbol, "productType": BITGET_PRODUCT,
    })
    written = 0
    stamp = now_ms()
    if isinstance(current, list) and current:
        rate = float(current[0]["fundingRate"])
        conn.execute(
            "INSERT OR REPLACE INTO funding(exchange, symbol, ts, rate, kind) VALUES (?, ?, ?, ?, ?)",
            ("bitget", symbol, stamp, rate, "current"),
        )
        written += 1
    history = request_data(f"{ROOT}/history-fund-rate", {
        "symbol": symbol, "productType": BITGET_PRODUCT, "pageSize": "20",
    })
    if isinstance(history, list):
        for row in history:
            conn.execute(
                "INSERT OR REPLACE INTO funding(exchange, symbol, ts, rate, kind) VALUES (?, ?, ?, ?, ?)",
                ("bitget", symbol, int(row["fundingTime"]), float(row["fundingRate"]), "history"),
            )
            written += 1
    return written


def probe_bitget_liquidations(symbol="BTCUSDT") -> tuple[bool, str]:
    url = f"{ROOT}/liquidations"
    try:
        response = requests.get(url, params={"symbol": symbol, "productType": BITGET_PRODUCT}, timeout=(3, 8))
    except requests.RequestException as exc:
        return False, f"Bitget 强平接口连接失败：{type(exc).__name__}"
    if response.status_code == 404:
        return False, "Bitget 公开 REST 没有强平历史接口（HTTP 404）。未写入虚构强平行。"
    try:
        payload = response.json()
    except ValueError:
        return False, f"Bitget 强平接口返回非 JSON（HTTP {response.status_code}）"
    if response.status_code == 200 and payload.get("code") == "00000" and payload.get("data"):
        return True, "Bitget 公开强平接口可用"
    return False, f"Bitget 公开强平接口不可用（HTTP {response.status_code}，错误码 {payload.get('code')}）。未写入虚构强平行。"


def ingest_okx_liquidations(conn, symbol):
    uly = OKX_MAP.get(symbol)
    if not uly:
        return 0
    response = requests.get(OKX_LIQ, params={
        "instType": "SWAP", "uly": uly, "state": "filled", "limit": "50",
    }, timeout=(3, 8))
    if response.status_code == 429:
        raise MarketDataError("OKX 强平接口触发限速")
    response.raise_for_status()
    payload = response.json()
    if payload.get("code") != "0":
        raise MarketDataError(f"OKX 强平接口异常（{payload.get('code')}）")
    written = 0
    for block in payload.get("data") or []:
        inst = block.get("instId") or ""
        for row in block.get("details") or []:
            ts = int(row.get("ts") or row.get("time") or 0)
            price = float(row.get("bkPx") or 0)
            size = float(row.get("sz") or 0)
            if ts <= 0 or price <= 0 or size <= 0:
                continue
            conn.execute(
                """INSERT OR IGNORE INTO liquidations(
                    exchange, symbol, ts, side, pos_side, price, size
                ) VALUES (?, ?, ?, ?, ?, ?, ?)""",
                ("okx", inst or symbol, ts, str(row.get("side") or ""), str(row.get("posSide") or ""), price, size),
            )
            written += 1
    return written


def _rebuild_orderflow(conn, symbol):
    rows = conn.execute(
        "SELECT ts, price, size, side FROM trades WHERE exchange='bitget' AND symbol=? ORDER BY ts",
        (symbol,),
    ).fetchall()
    buckets = defaultdict(lambda: {"buy_volume": 0.0, "sell_volume": 0.0, "buy_count": 0, "sell_count": 0})
    prints = defaultdict(lambda: {"buy": 0.0, "sell": 0.0})
    for row in rows:
        bucket = int(row["ts"]) // 60_000 * 60_000
        side = "buy" if str(row["side"]).lower() in {"buy", "b"} else "sell"
        buckets[bucket][f"{side}_volume"] += float(row["size"])
        buckets[bucket][f"{side}_count"] += 1
        price = round(float(row["price"]), 1 if symbol.startswith("BTC") else 2)
        prints[(bucket, price)][side] += float(row["size"])
    for bucket, item in buckets.items():
        delta = item["buy_volume"] - item["sell_volume"]
        conn.execute(
            """INSERT OR REPLACE INTO orderflow(
                exchange, symbol, bucket_ts, buy_volume, sell_volume, buy_count, sell_count, delta
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
            ("bitget", symbol, bucket, item["buy_volume"], item["sell_volume"],
             item["buy_count"], item["sell_count"], delta),
        )
    for (bucket, price), item in prints.items():
        conn.execute(
            """INSERT OR REPLACE INTO footprint(
                exchange, symbol, bucket_ts, price, buy_volume, sell_volume
            ) VALUES (?, ?, ?, ?, ?, ?)""",
            ("bitget", symbol, bucket, price, item["buy"], item["sell"]),
        )


def ingest_realtime(symbols=CORE_SYMBOLS) -> dict:
    """High-frequency snapshot into SQLite. Does not talk to Google Drive."""
    summary = {"trades": 0, "books": 0, "errors": []}
    with session() as conn:
        for symbol in symbols:
            try:
                summary["trades"] += ingest_trades(conn, symbol, 100)
                _sleep_rate()
                summary["books"] += ingest_orderbook(conn, symbol)
                _sleep_rate()
            except Exception as exc:
                summary["errors"].append(f"{symbol}: {exc}")
        set_source(conn, "bitget-realtime", not summary["errors"],
                   "本地库已写入成交与订单簿" if not summary["errors"] else "; ".join(summary["errors"])[:400])
    return summary


def ingest_hourly(symbols=CORE_SYMBOLS) -> dict:
    summary = {"candles": 0, "trades": 0, "oi": 0, "funding": 0, "liquidations": 0, "errors": [], "gaps": []}
    with session() as conn:
        ok_liq, liq_note = probe_bitget_liquidations()
        set_source(conn, "bitget-liquidations", ok_liq, liq_note)
        if not ok_liq:
            summary["gaps"].append(liq_note)
        for symbol in symbols:
            try:
                for interval in CANDLE_INTERVALS:
                    summary["candles"] += ingest_candles(conn, symbol, interval, 200)
                    _sleep_rate()
                summary["trades"] += ingest_history_trades(conn, symbol, 100)
                _sleep_rate()
                summary["oi"] += ingest_open_interest(conn, symbol)
                _sleep_rate()
                summary["funding"] += ingest_funding(conn, symbol)
                _sleep_rate()
                ingest_orderbook(conn, symbol)
                _sleep_rate()
            except Exception as exc:
                summary["errors"].append(f"{symbol}: {exc}")
            try:
                summary["liquidations"] += ingest_okx_liquidations(conn, symbol)
                _sleep_rate()
            except Exception as exc:
                summary["errors"].append(f"okx-liq {symbol}: {exc}")
        set_source(conn, "bitget-hourly", not any(item.startswith(tuple(symbols)) or ": " in item and not item.startswith("okx") for item in summary["errors"]),
                   "小时增量已写入本地库" if not summary["errors"] else "; ".join(summary["errors"])[:400])
        set_source(conn, "okx-liquidations", summary["liquidations"] > 0,
                   f"OKX 公开强平写入 {summary['liquidations']} 条" if summary["liquidations"] else "OKX 公开强平本次没有新行或读取失败")
        set_source(conn, "binance", False, "本环境访问 Binance 合约接口返回限制，未把币安数据写入，也未用其他交易所冒充币安。")
    return summary
