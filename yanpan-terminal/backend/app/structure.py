"""ICT/SMC-style market structure from OHLC. Swings confirm only after right bars."""
from __future__ import annotations

from typing import Any, Dict, List, Optional, Sequence

from .indicators import r


def find_swings(candles: Sequence[Dict[str, Any]], left: int = 2, right: int = 2) -> List[Dict[str, Any]]:
    n = len(candles)
    out: List[Dict[str, Any]] = []
    if n < left + right + 1:
        return out
    highs = [float(c["high"]) for c in candles]
    lows = [float(c["low"]) for c in candles]
    for i in range(left, n - right):
        is_h = all(highs[i] >= highs[j] for j in range(i - left, i)) and all(
            highs[i] > highs[j] for j in range(i + 1, i + right + 1)
        )
        if is_h:
            out.append({
                "index": i,
                "time": int(candles[i]["open_time_ms"]),
                "price": highs[i],
                "kind": "high",
                "confirm_index": i + right,
                "confirm_time": int(candles[i + right]["open_time_ms"]),
            })
        is_l = all(lows[i] <= lows[j] for j in range(i - left, i)) and all(
            lows[i] < lows[j] for j in range(i + 1, i + right + 1)
        )
        if is_l:
            out.append({
                "index": i,
                "time": int(candles[i]["open_time_ms"]),
                "price": lows[i],
                "kind": "low",
                "confirm_index": i + right,
                "confirm_time": int(candles[i + right]["open_time_ms"]),
            })
    out.sort(key=lambda s: (s["index"], 0 if s["kind"] == "low" else 1))
    last_high = last_low = None
    for s in out:
        if s["kind"] == "high":
            if last_high is None:
                s["label"] = "H"
            elif s["price"] > last_high["price"]:
                s["label"] = "HH"
            elif s["price"] < last_high["price"]:
                s["label"] = "LH"
            else:
                s["label"] = "EQH"
            last_high = s
        else:
            if last_low is None:
                s["label"] = "L"
            elif s["price"] > last_low["price"]:
                s["label"] = "HL"
            elif s["price"] < last_low["price"]:
                s["label"] = "LL"
            else:
                s["label"] = "EQL"
            last_low = s
    return out


def market_structure(candles: Sequence[Dict[str, Any]], left: int = 2, right: int = 2) -> Dict[str, Any]:
    swings = find_swings(candles, left, right)
    events: List[Dict[str, Any]] = []
    trend = "ranging"
    broken_highs: set[int] = set()
    broken_lows: set[int] = set()
    by_confirm = sorted(swings, key=lambda s: s["confirm_index"])
    known = 0
    ref_high: Optional[Dict[str, Any]] = None
    ref_low: Optional[Dict[str, Any]] = None
    for i, c in enumerate(candles):
        while known < len(by_confirm) and by_confirm[known]["confirm_index"] <= i:
            s = by_confirm[known]
            known += 1
            if s["kind"] == "high":
                ref_high = s
            else:
                ref_low = s
        close = float(c["close"])
        if ref_high is not None and ref_high["index"] not in broken_highs and close > ref_high["price"] and i >= ref_high["confirm_index"]:
            broken_highs.add(ref_high["index"])
            etype = "CHoCH" if trend == "bearish" else "BOS"
            events.append({
                "index": i,
                "time": int(c["open_time_ms"]),
                "type": etype,
                "mss": etype == "CHoCH",
                "direction": "bullish",
                "price": r(close),
                "level": r(ref_high["price"]),
                "label": "CHoCH/MSS ↑ 结构转多" if etype == "CHoCH" else "BOS ↑ 突破前高",
                "level_time": ref_high["time"],
            })
            trend = "bullish"
        if ref_low is not None and ref_low["index"] not in broken_lows and close < ref_low["price"] and i >= ref_low["confirm_index"]:
            broken_lows.add(ref_low["index"])
            etype = "CHoCH" if trend == "bullish" else "BOS"
            events.append({
                "index": i,
                "time": int(c["open_time_ms"]),
                "type": etype,
                "mss": etype == "CHoCH",
                "direction": "bearish",
                "price": r(close),
                "level": r(ref_low["price"]),
                "label": "CHoCH/MSS ↓ 结构转空" if etype == "CHoCH" else "BOS ↓ 跌破前低",
                "level_time": ref_low["time"],
            })
            trend = "bearish"
    if not events:
        highs = [s for s in swings if s["kind"] == "high"]
        lows = [s for s in swings if s["kind"] == "low"]
        if len(highs) >= 2 and len(lows) >= 2:
            if highs[-1].get("label") == "HH" and lows[-1].get("label") == "HL":
                trend = "bullish"
            elif highs[-1].get("label") == "LH" and lows[-1].get("label") == "LL":
                trend = "bearish"
    return {
        "trend": trend,
        "swings": [
            {
                "index": s["index"],
                "time": s["time"],
                "price": r(s["price"]),
                "kind": s["kind"],
                "label": s.get("label"),
                "confirm_time": s["confirm_time"],
            }
            for s in swings[-60:]
        ],
        "events": events[-40:],
        "last_event": events[-1] if events else None,
        "all_events": events,
        "all_swings": swings,
    }


def liquidity_sweeps(candles: Sequence[Dict[str, Any]], swings: Sequence[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Wick takes a confirmed swing then close returns inside."""
    out: List[Dict[str, Any]] = []
    confirmed = sorted(swings, key=lambda s: s["confirm_index"])
    known_highs: List[Dict[str, Any]] = []
    known_lows: List[Dict[str, Any]] = []
    k = 0
    for i, c in enumerate(candles):
        while k < len(confirmed) and confirmed[k]["confirm_index"] <= i:
            s = confirmed[k]
            (known_highs if s["kind"] == "high" else known_lows).append(s)
            k += 1
        high, low, close = float(c["high"]), float(c["low"]), float(c["close"])
        if known_highs:
            lvl = known_highs[-1]
            if high > lvl["price"] and close < lvl["price"] and i > lvl["confirm_index"]:
                out.append({
                    "index": i,
                    "time": int(c["open_time_ms"]),
                    "type": "buy_side_sweep",
                    "direction": "bearish",
                    "label": "买方流动性扫荡（上影刺破前高后收回）",
                    "level": r(lvl["price"]),
                    "wick": r(high),
                    "close": r(close),
                })
        if known_lows:
            lvl = known_lows[-1]
            if low < lvl["price"] and close > lvl["price"] and i > lvl["confirm_index"]:
                out.append({
                    "index": i,
                    "time": int(c["open_time_ms"]),
                    "type": "sell_side_sweep",
                    "direction": "bullish",
                    "label": "卖方流动性扫荡（下影刺破前低后收回）",
                    "level": r(lvl["price"]),
                    "wick": r(low),
                    "close": r(close),
                })
    return out[-30:]


def fair_value_gaps(candles: Sequence[Dict[str, Any]]) -> List[Dict[str, Any]]:
    out: List[Dict[str, Any]] = []
    for i in range(2, len(candles)):
        c0, c2 = candles[i - 2], candles[i]
        if float(c0["high"]) < float(c2["low"]):
            out.append({
                "index": i,
                "time": int(c2["open_time_ms"]),
                "type": "bullish_fvg",
                "direction": "bullish",
                "label": "看涨公允缺口 FVG",
                "top": r(float(c2["low"])),
                "bottom": r(float(c0["high"])),
            })
        if float(c0["low"]) > float(c2["high"]):
            out.append({
                "index": i,
                "time": int(c2["open_time_ms"]),
                "type": "bearish_fvg",
                "direction": "bearish",
                "label": "看跌公允缺口 FVG",
                "top": r(float(c0["low"])),
                "bottom": r(float(c2["high"])),
            })
    return out[-30:]


def order_blocks(candles: Sequence[Dict[str, Any]], events: Sequence[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Last opposite candle before a BOS/CHoCH displacement."""
    out: List[Dict[str, Any]] = []
    for ev in events:
        i = int(ev["index"])
        look_from = max(0, i - 8)
        chosen = None
        if ev["direction"] == "bullish":
            for j in range(i - 1, look_from - 1, -1):
                if float(candles[j]["close"]) < float(candles[j]["open"]):
                    chosen = j
                    break
            if chosen is not None:
                c = candles[chosen]
                out.append({
                    "index": chosen,
                    "time": int(c["open_time_ms"]),
                    "type": "bullish_ob",
                    "direction": "bullish",
                    "label": "看涨订单块",
                    "top": r(float(c["high"])),
                    "bottom": r(float(c["low"])),
                    "event_time": ev["time"],
                })
        else:
            for j in range(i - 1, look_from - 1, -1):
                if float(candles[j]["close"]) > float(candles[j]["open"]):
                    chosen = j
                    break
            if chosen is not None:
                c = candles[chosen]
                out.append({
                    "index": chosen,
                    "time": int(c["open_time_ms"]),
                    "type": "bearish_ob",
                    "direction": "bearish",
                    "label": "看跌订单块",
                    "top": r(float(c["high"])),
                    "bottom": r(float(c["low"])),
                    "event_time": ev["time"],
                })
    return out[-20:]


def liquidity_zones(candles: Sequence[Dict[str, Any]], swings: Sequence[Dict[str, Any]]) -> Dict[str, Any]:
    if not candles:
        return {"above": [], "below": []}
    price = float(candles[-1]["close"])
    recent = [s for s in swings if s["index"] >= max(0, len(candles) - 180)]
    above = [
        {"price": r(s["price"]), "label": s.get("label"), "time": s["time"], "kind": "buy_side"}
        for s in recent if s["kind"] == "high" and s["price"] > price
    ]
    below = [
        {"price": r(s["price"]), "label": s.get("label"), "time": s["time"], "kind": "sell_side"}
        for s in recent if s["kind"] == "low" and s["price"] < price
    ]
    above.sort(key=lambda z: z["price"])
    below.sort(key=lambda z: -z["price"])
    return {"above": above[:6], "below": below[:6]}
