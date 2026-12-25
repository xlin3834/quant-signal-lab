"""Order-flow summaries from public trades and L2 books. No synthetic prints."""
from __future__ import annotations

from typing import Any, Dict, List, Optional, Sequence


def summarize_trades(trades: Sequence[Dict[str, Any]]) -> Dict[str, Any]:
    buy_vol = sell_vol = buy_notional = sell_notional = 0.0
    cvd = []
    acc = 0.0
    ordered = sorted(trades, key=lambda t: int(t.get("ts_ms") or 0))
    for t in ordered:
        size = float(t.get("size_base") or 0.0)
        notional = float(t.get("notional_usd") or 0.0)
        side = str(t.get("side") or "").lower()
        if side == "buy":
            buy_vol += size
            buy_notional += notional
            acc += size
        elif side == "sell":
            sell_vol += size
            sell_notional += notional
            acc -= size
        cvd.append({
            "time": int(t.get("ts_ms") or 0),
            "cvd": round(acc, 8),
            "price": float(t.get("price") or 0.0),
            "side": side,
            "size": size,
        })
    total = buy_vol + sell_vol
    return {
        "trade_count": len(ordered),
        "taker_buy_vol": round(buy_vol, 8),
        "taker_sell_vol": round(sell_vol, 8),
        "net_delta_vol": round(buy_vol - sell_vol, 8),
        "taker_buy_notional_usd": round(buy_notional, 4),
        "taker_sell_notional_usd": round(sell_notional, 4),
        "net_delta_notional_usd": round(buy_notional - sell_notional, 4),
        "buy_ratio_pct": round(buy_vol / total * 100.0, 2) if total else None,
        "cvd_series": cvd,
        "window_start_ms": int(ordered[0]["ts_ms"]) if ordered else None,
        "window_end_ms": int(ordered[-1]["ts_ms"]) if ordered else None,
    }


def book_imbalance(levels: Sequence[Dict[str, Any]], depth: int = 10) -> Dict[str, Any]:
    bids = [x for x in levels if x.get("side") == "bid"]
    asks = [x for x in levels if x.get("side") == "ask"]
    bids = sorted(bids, key=lambda x: int(x.get("level") or 0))[:depth]
    asks = sorted(asks, key=lambda x: int(x.get("level") or 0))[:depth]
    bid_n = sum(float(x.get("notional_usd") or 0.0) for x in bids)
    ask_n = sum(float(x.get("notional_usd") or 0.0) for x in asks)
    denom = bid_n + ask_n
    best_bid = float(bids[0]["price"]) if bids else None
    best_ask = float(asks[0]["price"]) if asks else None
    spread_bps = None
    if best_bid and best_ask and best_bid > 0:
        mid = (best_bid + best_ask) / 2.0
        spread_bps = (best_ask - best_bid) / mid * 10_000 if mid else None
    return {
        "best_bid": best_bid,
        "best_ask": best_ask,
        "spread_bps": round(spread_bps, 4) if spread_bps is not None else None,
        "bid_notional_usd": round(bid_n, 4),
        "ask_notional_usd": round(ask_n, 4),
        "imbalance": round((bid_n - ask_n) / denom, 4) if denom else None,
        "bids": bids,
        "asks": asks,
        "depth": depth,
    }


def footprint_from_trades(trades: Sequence[Dict[str, Any]], buckets: int = 16) -> List[Dict[str, Any]]:
    if not trades:
        return []
    prices = [float(t["price"]) for t in trades]
    lo, hi = min(prices), max(prices)
    if hi <= lo:
        hi = lo * 1.0001 + 1e-12
    step = (hi - lo) / buckets
    rows = [{"price_bucket": lo + (i + 0.5) * step, "buy_vol": 0.0, "sell_vol": 0.0, "trade_count": 0} for i in range(buckets)]
    for t in trades:
        idx = min(max(int((float(t["price"]) - lo) / step), 0), buckets - 1)
        size = float(t.get("size_base") or 0.0)
        if str(t.get("side")).lower() == "buy":
            rows[idx]["buy_vol"] += size
        else:
            rows[idx]["sell_vol"] += size
        rows[idx]["trade_count"] += 1
    for row in rows:
        row["delta_vol"] = row["buy_vol"] - row["sell_vol"]
        row["total_vol"] = row["buy_vol"] + row["sell_vol"]
        row["price_bucket"] = round(row["price_bucket"], 8)
        row["buy_vol"] = round(row["buy_vol"], 8)
        row["sell_vol"] = round(row["sell_vol"], 8)
        row["delta_vol"] = round(row["delta_vol"], 8)
        row["total_vol"] = round(row["total_vol"], 8)
    return rows


def snapshot_cvd(rows: Sequence[Dict[str, Any]]) -> List[Dict[str, Any]]:
    out = []
    for row in rows:
        item = dict(row)
        out.append(item)
    return out
