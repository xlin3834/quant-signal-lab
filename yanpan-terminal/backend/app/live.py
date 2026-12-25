"""Refresh current public market data. Failures are recorded, never filled with fake prices."""
from __future__ import annotations

import time
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

import httpx

from .config import EXCHANGES, GATE_CONTRACT, GATE_QUANTO, HL_COIN, OKX_INST, SYMBOLS, TF_MS

UA = {"User-Agent": "yanpan-terminal/1.0 research public-data"}


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _client() -> httpx.Client:
    return httpx.Client(timeout=12.0, headers=UA, follow_redirects=True)


def _get(client: httpx.Client, url: str, **kwargs) -> Any:
    r = client.get(url, **kwargs)
    r.raise_for_status()
    return r.json()


def _post(client: httpx.Client, url: str, payload: dict) -> Any:
    r = client.post(url, json=payload)
    r.raise_for_status()
    return r.json()


def _num(value: Any) -> Optional[float]:
    if value in (None, ""):
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def comparable_open_interest(
    exchange: str,
    symbol: str,
    live: Optional[Dict[str, Any]],
    ticker: Optional[Dict[str, Any]] = None,
) -> Optional[Dict[str, Any]]:
    """Convert each venue's native open-interest field into coin quantity and USD notional.

    Bitget holdingAmount and Hyperliquid openInterest are coin quantity.
    OKX oi is contracts; oiCcy is coin quantity; oiUsd is USD notional.
    Gate total_size is contract count and must be multiplied by quanto_multiplier.
    """
    if not live:
        return None
    coin = symbol.replace("USDT", "")
    mark = _num(live.get("mark_price")) or _num((ticker or {}).get("last"))
    unit = live.get("oi_unit")

    if exchange == "okx":
        usd = _num(live.get("open_interest_usd"))
        contracts = _num(live.get("open_interest_contracts"))
        base = _num(live.get("open_interest_coin"))
        legacy_base = _num(live.get("open_interest_base"))
        if contracts is None and unit != "base_coin":
            # Older cache stored the OKX contract count in open_interest_base.
            if legacy_base is not None and (base is None or (usd and mark and legacy_base > (usd / mark) * 5)):
                contracts = legacy_base
        if base is None:
            base = legacy_base if contracts is None else None
        if base is None and usd is not None and mark:
            base = usd / mark
        if usd is None and base is not None and mark:
            usd = base * mark
        return {
            "open_interest_usd": None if usd is None else round(usd, 2),
            "open_interest_base": None if base is None else round(base, 6),
            "base_unit": coin,
            "raw_value": contracts if contracts is not None else base,
            "raw_unit": "张合约" if contracts is not None else coin,
            "mark_price": mark,
            "method": "OKX 公开接口：oi 为合约张数，oiCcy 为币数量，oiUsd 为美元名义。比较列使用美元名义。",
        }

    if exchange == "gate":
        mult = _num(live.get("quanto_multiplier")) or GATE_QUANTO.get(symbol)
        contracts = _num(live.get("open_interest_contracts"))
        base = _num(live.get("open_interest_base"))
        usd = _num(live.get("open_interest_usd"))
        if contracts is None and unit != "base_coin" and usd is None and base is not None:
            # Older cache stored Gate total_size (contracts) in open_interest_base.
            contracts = base
            base = contracts * mult if mult else None
        elif contracts is None and base is not None and mult and unit == "contracts":
            contracts = base / mult if mult else None
        if base is None and contracts is not None and mult:
            base = contracts * mult
        if usd is None and base is not None and mark:
            usd = base * mark
        return {
            "open_interest_usd": None if usd is None else round(usd, 2),
            "open_interest_base": None if base is None else round(base, 6),
            "base_unit": coin,
            "raw_value": contracts,
            "raw_unit": "张合约",
            "mark_price": mark,
            "quanto_multiplier": mult,
            "method": (
                f"Gate total_size 为合约张数。币数量 = 张数 × quanto_multiplier {mult}。"
                "美元名义 = 币数量 × 标记价格。"
            ),
        }

    base = _num(live.get("open_interest_base"))
    usd = _num(live.get("open_interest_usd"))
    if usd is None and base is not None and mark:
        usd = base * mark
    venue = "Bitget holdingAmount" if exchange == "bitget" else "Hyperliquid openInterest"
    return {
        "open_interest_usd": None if usd is None else round(usd, 2),
        "open_interest_base": None if base is None else round(base, 6),
        "base_unit": coin,
        "raw_value": base,
        "raw_unit": coin,
        "mark_price": mark,
        "method": f"{venue} 为币数量。美元名义 = 币数量 × 标记价格。",
    }


def _closed_rows(rows: List[Dict[str, Any]], timeframe: str) -> List[Dict[str, Any]]:
    now_ms = int(time.time() * 1000)
    tf = TF_MS[timeframe]
    return [r for r in rows if int(r["open_time_ms"]) + tf <= now_ms]


def fetch_bitget(client: httpx.Client) -> Dict[str, Any]:
    out = {"tickers": [], "klines": [], "orderbooks": [], "trades": [], "oi": []}
    gran = {"1h": "1H", "4h": "4H", "1d": "1D"}
    for symbol in SYMBOLS:
        t = _get(client, "https://api.bitget.com/api/v2/mix/market/ticker", params={"symbol": symbol, "productType": "USDT-FUTURES"})
        d = (t.get("data") or [None])[0]
        if d:
            last = float(d["lastPr"])
            open24 = float(d.get("open24h") or d.get("openUtc") or last)
            out["tickers"].append({
                "exchange": "bitget", "symbol": symbol, "last": last,
                "change_pct": (last - open24) / open24 * 100.0 if open24 else None,
                "high24h": float(d.get("high24h") or 0), "low24h": float(d.get("low24h") or 0),
                "volume_quote": float(d.get("quoteVolume") or d.get("usdtVolume") or 0),
                "funding_rate": float(d["fundingRate"]) if d.get("fundingRate") not in (None, "") else None,
                "source": "bitget public REST", "asof": _now(), "stale": False,
            })
            base_oi = float(d["holdingAmount"]) if d.get("holdingAmount") not in (None, "") else None
            mark = float(d["markPrice"]) if d.get("markPrice") not in (None, "") else last
            out["oi"].append({
                "exchange": "bitget", "symbol": symbol,
                "open_interest_base": base_oi,
                "open_interest_usd": None if base_oi is None else base_oi * mark,
                "oi_unit": "base_coin",
                "mark_price": mark,
                "index_price": float(d["indexPrice"]) if d.get("indexPrice") not in (None, "") else None,
                "funding_rate": float(d["fundingRate"]) if d.get("fundingRate") not in (None, "") else None,
                "source": "bitget public REST", "asof": _now(),
            })
        for tf, g in gran.items():
            raw = _get(client, "https://api.bitget.com/api/v2/mix/market/candles", params={
                "symbol": symbol, "productType": "USDT-FUTURES", "granularity": g, "limit": "200",
            })
            rows = []
            for item in raw.get("data") or []:
                rows.append({
                    "exchange": "bitget", "symbol": symbol, "timeframe": tf,
                    "open_time_ms": int(item[0]), "open": float(item[1]), "high": float(item[2]),
                    "low": float(item[3]), "close": float(item[4]),
                    "volume_base": float(item[5]), "volume_quote": float(item[6]) if len(item) > 6 else 0.0,
                    "source": "bitget live REST",
                })
            rows.sort(key=lambda r: r["open_time_ms"])
            out["klines"].append({"exchange": "bitget", "symbol": symbol, "timeframe": tf, "rows": rows})
        book = _get(client, "https://api.bitget.com/api/v2/mix/market/merge-depth", params={
            "symbol": symbol, "productType": "USDT-FUTURES", "limit": "50",
        })
        levels = []
        data = book.get("data") or {}
        for i, lv in enumerate(data.get("bids") or [], start=1):
            px, sz = float(lv[0]), float(lv[1])
            levels.append({"exchange": "bitget", "symbol": symbol, "side": "bid", "level": i, "price": px, "size_base": sz, "notional_usd": px * sz, "snapshot_utc": _now()})
        for i, lv in enumerate(data.get("asks") or [], start=1):
            px, sz = float(lv[0]), float(lv[1])
            levels.append({"exchange": "bitget", "symbol": symbol, "side": "ask", "level": i, "price": px, "size_base": sz, "notional_usd": px * sz, "snapshot_utc": _now()})
        out["orderbooks"].append({"exchange": "bitget", "symbol": symbol, "levels": levels})
        fills = _get(client, "https://api.bitget.com/api/v2/mix/market/fills", params={
            "symbol": symbol, "productType": "USDT-FUTURES", "limit": "100",
        })
        trades = []
        for item in fills.get("data") or []:
            px, sz = float(item["price"]), float(item["size"])
            trades.append({
                "exchange": "bitget", "symbol": symbol, "trade_id": str(item.get("tradeId")),
                "ts_ms": int(item["ts"]), "side": str(item.get("side") or "").lower(),
                "price": px, "size_base": sz, "notional_usd": px * sz,
            })
        out["trades"].append({"exchange": "bitget", "symbol": symbol, "rows": trades})
        time.sleep(0.05)
    return out


def fetch_okx(client: httpx.Client) -> Dict[str, Any]:
    out = {"tickers": [], "klines": [], "orderbooks": [], "trades": [], "oi": []}
    bar = {"1h": "1H", "4h": "4H", "1d": "1D"}
    for symbol in SYMBOLS:
        inst = OKX_INST[symbol]
        t = _get(client, "https://www.okx.com/api/v5/market/ticker", params={"instId": inst})
        d = (t.get("data") or [None])[0]
        if d:
            last = float(d["last"])
            open24 = float(d.get("open24h") or last)
            out["tickers"].append({
                "exchange": "okx", "symbol": symbol, "last": last,
                "change_pct": (last - open24) / open24 * 100.0 if open24 else None,
                "high24h": float(d.get("high24h") or 0), "low24h": float(d.get("low24h") or 0),
                "volume_quote": float(d.get("volCcy24h") or 0),
                "source": "okx public REST", "asof": _now(), "stale": False,
            })
        for tf, b in bar.items():
            raw = _get(client, "https://www.okx.com/api/v5/market/candles", params={"instId": inst, "bar": b, "limit": "200"})
            rows = []
            for item in raw.get("data") or []:
                rows.append({
                    "exchange": "okx", "symbol": symbol, "timeframe": tf,
                    "open_time_ms": int(item[0]), "open": float(item[1]), "high": float(item[2]),
                    "low": float(item[3]), "close": float(item[4]),
                    "volume_base": float(item[6]) if len(item) > 6 else float(item[5]),
                    "volume_quote": float(item[7]) if len(item) > 7 else 0.0,
                    "source": "okx live REST",
                })
            rows.sort(key=lambda r: r["open_time_ms"])
            out["klines"].append({"exchange": "okx", "symbol": symbol, "timeframe": tf, "rows": rows})
        book = _get(client, "https://www.okx.com/api/v5/market/books", params={"instId": inst, "sz": "50"})
        levels = []
        data = (book.get("data") or [{}])[0]
        for i, lv in enumerate(data.get("bids") or [], start=1):
            px, sz = float(lv[0]), float(lv[1])
            levels.append({"exchange": "okx", "symbol": symbol, "side": "bid", "level": i, "price": px, "size_base": sz, "notional_usd": px * sz, "snapshot_utc": _now()})
        for i, lv in enumerate(data.get("asks") or [], start=1):
            px, sz = float(lv[0]), float(lv[1])
            levels.append({"exchange": "okx", "symbol": symbol, "side": "ask", "level": i, "price": px, "size_base": sz, "notional_usd": px * sz, "snapshot_utc": _now()})
        out["orderbooks"].append({"exchange": "okx", "symbol": symbol, "levels": levels})
        fills = _get(client, "https://www.okx.com/api/v5/market/trades", params={"instId": inst, "limit": "100"})
        trades = []
        for item in fills.get("data") or []:
            px, sz = float(item["px"]), float(item["sz"])
            trades.append({
                "exchange": "okx", "symbol": symbol, "trade_id": str(item.get("tradeId")),
                "ts_ms": int(item["ts"]), "side": str(item.get("side") or "").lower(),
                "price": px, "size_base": sz, "notional_usd": px * sz,
            })
        out["trades"].append({"exchange": "okx", "symbol": symbol, "rows": trades})
        oi = _get(client, "https://www.okx.com/api/v5/public/open-interest", params={"instType": "SWAP", "instId": inst})
        fr = _get(client, "https://www.okx.com/api/v5/public/funding-rate", params={"instId": inst})
        od = (oi.get("data") or [None])[0] or {}
        fd = (fr.get("data") or [None])[0] or {}
        contracts = float(od["oi"]) if od.get("oi") not in (None, "") else None
        coin_oi = float(od["oiCcy"]) if od.get("oiCcy") not in (None, "") else None
        usd_oi = float(od["oiUsd"]) if od.get("oiUsd") not in (None, "") else None
        out["oi"].append({
            "exchange": "okx", "symbol": symbol,
            "open_interest_contracts": contracts,
            "open_interest_base": coin_oi,
            "open_interest_coin": coin_oi,
            "open_interest_usd": usd_oi,
            "oi_unit": "contracts",
            "funding_rate": float(fd["fundingRate"]) if fd.get("fundingRate") not in (None, "") else None,
            "source": "okx public REST", "asof": _now(),
        })
        time.sleep(0.05)
    return out


def fetch_gate(client: httpx.Client) -> Dict[str, Any]:
    out = {"tickers": [], "klines": [], "orderbooks": [], "trades": [], "oi": []}
    for symbol in SYMBOLS:
        contract = GATE_CONTRACT[symbol]
        t = _get(client, "https://api.gateio.ws/api/v4/futures/usdt/tickers", params={"contract": contract})
        d = t[0] if isinstance(t, list) and t else t
        if d:
            last = float(d["last"])
            out["tickers"].append({
                "exchange": "gate", "symbol": symbol, "last": last,
                "change_pct": float(d["change_percentage"]) if d.get("change_percentage") not in (None, "") else None,
                "high24h": float(d.get("high_24h") or 0), "low24h": float(d.get("low_24h") or 0),
                "volume_quote": float(d.get("volume_24h_quote") or d.get("volume_24h") or 0),
                "funding_rate": float(d["funding_rate"]) if d.get("funding_rate") not in (None, "") else None,
                "source": "gate public REST", "asof": _now(), "stale": False,
            })
            contracts = float(d["total_size"]) if d.get("total_size") not in (None, "") else None
            mark = float(d["mark_price"]) if d.get("mark_price") not in (None, "") else last
            mult = GATE_QUANTO.get(symbol)
            mult_source = "gate public contract spec fallback"
            try:
                info = _get(client, f"https://api.gateio.ws/api/v4/futures/usdt/contracts/{contract}")
                if info.get("quanto_multiplier") not in (None, ""):
                    mult = float(info["quanto_multiplier"])
                    mult_source = "gate public contract REST"
            except Exception:  # noqa: BLE001
                pass
            base_oi = None if contracts is None or not mult else contracts * mult
            out["oi"].append({
                "exchange": "gate", "symbol": symbol,
                "open_interest_contracts": contracts,
                "open_interest_base": base_oi,
                "open_interest_usd": None if base_oi is None else base_oi * mark,
                "quanto_multiplier": mult,
                "quanto_source": mult_source,
                "oi_unit": "contracts",
                "mark_price": mark,
                "index_price": float(d["index_price"]) if d.get("index_price") not in (None, "") else None,
                "funding_rate": float(d["funding_rate"]) if d.get("funding_rate") not in (None, "") else None,
                "source": "gate public REST", "asof": _now(),
            })
        for tf in ("1h", "4h", "1d"):
            raw = _get(client, "https://api.gateio.ws/api/v4/futures/usdt/candlesticks", params={
                "contract": contract, "interval": tf, "limit": "200",
            })
            rows = []
            for item in raw:
                rows.append({
                    "exchange": "gate", "symbol": symbol, "timeframe": tf,
                    "open_time_ms": int(item["t"]) * 1000, "open": float(item["o"]), "high": float(item["h"]),
                    "low": float(item["l"]), "close": float(item["c"]),
                    "volume_base": float(item.get("v") or 0), "volume_quote": float(item.get("sum") or 0),
                    "source": "gate live REST",
                })
            rows.sort(key=lambda r: r["open_time_ms"])
            out["klines"].append({"exchange": "gate", "symbol": symbol, "timeframe": tf, "rows": rows})
        book = _get(client, "https://api.gateio.ws/api/v4/futures/usdt/order_book", params={"contract": contract, "limit": "50"})
        levels = []
        for i, lv in enumerate(book.get("bids") or [], start=1):
            px, sz = float(lv["p"]), float(lv["s"])
            levels.append({"exchange": "gate", "symbol": symbol, "side": "bid", "level": i, "price": px, "size_base": sz, "notional_usd": px * sz, "snapshot_utc": _now()})
        for i, lv in enumerate(book.get("asks") or [], start=1):
            px, sz = float(lv["p"]), float(lv["s"])
            levels.append({"exchange": "gate", "symbol": symbol, "side": "ask", "level": i, "price": px, "size_base": sz, "notional_usd": px * sz, "snapshot_utc": _now()})
        out["orderbooks"].append({"exchange": "gate", "symbol": symbol, "levels": levels})
        fills = _get(client, "https://api.gateio.ws/api/v4/futures/usdt/trades", params={"contract": contract, "limit": "100"})
        trades = []
        for item in fills:
            px, sz = float(item["price"]), abs(float(item["size"]))
            side = "buy" if float(item["size"]) > 0 else "sell"
            trades.append({
                "exchange": "gate", "symbol": symbol, "trade_id": str(item.get("id")),
                "ts_ms": int(float(item["create_time"]) * 1000), "side": side,
                "price": px, "size_base": sz, "notional_usd": px * sz,
            })
        out["trades"].append({"exchange": "gate", "symbol": symbol, "rows": trades})
        time.sleep(0.05)
    return out


def fetch_hyperliquid(client: httpx.Client) -> Dict[str, Any]:
    out = {"tickers": [], "klines": [], "orderbooks": [], "trades": [], "oi": []}
    meta = _post(client, "https://api.hyperliquid.xyz/info", {"type": "metaAndAssetCtxs"})
    universe = (meta[0] or {}).get("universe") or []
    ctxs = meta[1] or []
    ctx_by = {}
    for i, u in enumerate(universe):
        if i < len(ctxs):
            ctx_by[u.get("name")] = ctxs[i]
    now = int(time.time() * 1000)
    for symbol in SYMBOLS:
        coin = HL_COIN[symbol]
        ctx = ctx_by.get(coin) or {}
        last = float(ctx["markPx"]) if ctx.get("markPx") not in (None, "") else None
        if last is not None:
            prev = float(ctx["prevDayPx"]) if ctx.get("prevDayPx") not in (None, "") else last
            out["tickers"].append({
                "exchange": "hyperliquid", "symbol": symbol, "last": last,
                "change_pct": (last - prev) / prev * 100.0 if prev else None,
                "funding_rate": float(ctx["funding"]) if ctx.get("funding") not in (None, "") else None,
                "source": "hyperliquid public REST", "asof": _now(), "stale": False,
            })
            base_oi = float(ctx["openInterest"]) if ctx.get("openInterest") not in (None, "") else None
            out["oi"].append({
                "exchange": "hyperliquid", "symbol": symbol,
                "open_interest_base": base_oi,
                "open_interest_usd": None if base_oi is None else base_oi * last,
                "oi_unit": "base_coin",
                "mark_price": last,
                "funding_rate": float(ctx["funding"]) if ctx.get("funding") not in (None, "") else None,
                "source": "hyperliquid public REST", "asof": _now(),
            })
        for tf, span in (("1h", 200), ("4h", 200), ("1d", 120)):
            start = now - span * TF_MS[tf]
            raw = _post(client, "https://api.hyperliquid.xyz/info", {
                "type": "candleSnapshot",
                "req": {"coin": coin, "interval": tf, "startTime": start, "endTime": now},
            })
            rows = []
            for item in raw or []:
                rows.append({
                    "exchange": "hyperliquid", "symbol": symbol, "timeframe": tf,
                    "open_time_ms": int(item["t"]), "open": float(item["o"]), "high": float(item["h"]),
                    "low": float(item["l"]), "close": float(item["c"]),
                    "volume_base": float(item.get("v") or 0), "volume_quote": 0.0,
                    "source": "hyperliquid live REST",
                })
            rows.sort(key=lambda r: r["open_time_ms"])
            out["klines"].append({"exchange": "hyperliquid", "symbol": symbol, "timeframe": tf, "rows": rows})
        book = _post(client, "https://api.hyperliquid.xyz/info", {"type": "l2Book", "coin": coin})
        levels = []
        sides = book.get("levels") or [[], []]
        for i, lv in enumerate(sides[0][:50], start=1):
            px, sz = float(lv["px"]), float(lv["sz"])
            levels.append({"exchange": "hyperliquid", "symbol": symbol, "side": "bid", "level": i, "price": px, "size_base": sz, "notional_usd": px * sz, "snapshot_utc": _now()})
        for i, lv in enumerate(sides[1][:50], start=1):
            px, sz = float(lv["px"]), float(lv["sz"])
            levels.append({"exchange": "hyperliquid", "symbol": symbol, "side": "ask", "level": i, "price": px, "size_base": sz, "notional_usd": px * sz, "snapshot_utc": _now()})
        out["orderbooks"].append({"exchange": "hyperliquid", "symbol": symbol, "levels": levels})
        fills = _post(client, "https://api.hyperliquid.xyz/info", {"type": "recentTrades", "coin": coin})
        trades = []
        for item in fills or []:
            px, sz = float(item["px"]), float(item["sz"])
            side = "buy" if str(item.get("side")).upper() in {"B", "BUY"} else "sell"
            trades.append({
                "exchange": "hyperliquid", "symbol": symbol, "trade_id": str(item.get("tid") or item.get("hash")),
                "ts_ms": int(item["time"]), "side": side, "price": px, "size_base": sz, "notional_usd": px * sz,
            })
        out["trades"].append({"exchange": "hyperliquid", "symbol": symbol, "rows": trades})
        time.sleep(0.05)
    return out


FETCHERS = {
    "bitget": fetch_bitget,
    "okx": fetch_okx,
    "gate": fetch_gate,
    "hyperliquid": fetch_hyperliquid,
}


def refresh_all() -> Dict[str, Any]:
    bundle: Dict[str, Any] = {
        "refreshed_at": _now(),
        "source_status": {},
        "tickers": [],
        "klines": [],
        "orderbooks": [],
        "trades": [],
        "oi": [],
    }
    with _client() as client:
        for name in EXCHANGES:
            try:
                part = FETCHERS[name](client)
                for key in ("tickers", "klines", "orderbooks", "trades", "oi"):
                    bundle[key].extend(part.get(key) or [])
                bundle["source_status"][name] = {"ok": True, "asof": _now(), "error": None}
            except Exception as exc:  # noqa: BLE001
                bundle["source_status"][name] = {"ok": False, "asof": _now(), "error": str(exc)}
    return bundle
