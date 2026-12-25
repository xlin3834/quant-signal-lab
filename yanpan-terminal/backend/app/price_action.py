"""Naked candlestick price-action patterns on closed bars."""
from __future__ import annotations

from typing import Any, Dict, List, Sequence


def _ohlc(c: Dict[str, Any]):
    return float(c["open"]), float(c["high"]), float(c["low"]), float(c["close"])


def detect_patterns(candles: Sequence[Dict[str, Any]]) -> List[Dict[str, Any]]:
    out: List[Dict[str, Any]] = []
    for i in range(1, len(candles)):
        o1, h1, l1, c1 = _ohlc(candles[i - 1])
        o2, h2, l2, c2 = _ohlc(candles[i])
        body2 = abs(c2 - o2)
        rng2 = h2 - l2
        if rng2 <= 0:
            continue
        found: List[Dict[str, Any]] = []
        if c2 > o2 and c1 < o1 and c2 >= o1 and o2 <= c1:
            found.append({"name": "bullish_engulfing", "label": "看涨吞没", "direction": "bullish"})
        if c2 < o2 and c1 > o1 and c2 <= o1 and o2 >= c1:
            found.append({"name": "bearish_engulfing", "label": "看跌吞没", "direction": "bearish"})
        upper = h2 - max(o2, c2)
        lower = min(o2, c2) - l2
        if body2 <= rng2 * 0.12:
            found.append({"name": "doji", "label": "十字星", "direction": "neutral"})
        if lower >= max(body2, rng2 * 0.05) * 2 and upper <= max(body2, rng2 * 0.05) * 0.8 and c2 >= o2:
            found.append({"name": "hammer", "label": "锤头线", "direction": "bullish"})
        if upper >= max(body2, rng2 * 0.05) * 2 and lower <= max(body2, rng2 * 0.05) * 0.8 and c2 <= o2:
            found.append({"name": "shooting_star", "label": "射击之星", "direction": "bearish"})
        if h2 <= h1 and l2 >= l1:
            found.append({"name": "inside_bar", "label": "孕线", "direction": "neutral"})
        if h2 >= h1 and l2 <= l1:
            found.append({"name": "outside_bar", "label": "外包线", "direction": "bullish" if c2 > o2 else "bearish"})
        if body2 / rng2 >= 0.72:
            found.append({
                "name": "strong_body",
                "label": "大实体阳线" if c2 > o2 else "大实体阴线",
                "direction": "bullish" if c2 > o2 else "bearish",
            })
        if i >= 2:
            o0, h0, l0, c0 = _ohlc(candles[i - 2])
            if c0 < o0 and abs(c1 - o1) <= (h1 - l1) * 0.3 and c2 > o2 and c2 > (o0 + c0) / 2:
                found.append({"name": "morning_star", "label": "启明星", "direction": "bullish"})
            if c0 > o0 and abs(c1 - o1) <= (h1 - l1) * 0.3 and c2 < o2 and c2 < (o0 + c0) / 2:
                found.append({"name": "evening_star", "label": "黄昏星", "direction": "bearish"})
        for item in found:
            out.append({
                **item,
                "index": i,
                "time": int(candles[i]["open_time_ms"]),
                "close": c2,
            })
    return out
