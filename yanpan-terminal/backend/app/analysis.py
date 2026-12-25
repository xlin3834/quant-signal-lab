"""Assemble module payloads from real candles and snapshot/live microstructure."""
from __future__ import annotations

from typing import Any, Dict, List, Optional, Sequence

from . import indicators as ind
from .price_action import detect_patterns
from .structure import (
    fair_value_gaps,
    liquidity_sweeps,
    liquidity_zones,
    market_structure,
    order_blocks,
)


def _series(times: List[int], values: List[Optional[float]]) -> List[Dict[str, Any]]:
    out = []
    for t, v in zip(times, values):
        if v is None:
            continue
        out.append({"time": t, "value": ind.r(v, 8)})
    return out


def indicator_payload(candles: Sequence[Dict[str, Any]]) -> Dict[str, Any]:
    closes = [float(c["close"]) for c in candles]
    times = [int(c["open_time_ms"]) for c in candles]
    e20, e50, e200 = ind.ema(closes, 20), ind.ema(closes, 50), ind.ema(closes, 200)
    rs = ind.rsi(closes, 14)
    atrs = ind.atr(candles, 14)
    macd_line, macd_sig, macd_hist = ind.macd(closes)
    bb_mid, bb_up, bb_lo = ind.bollinger(closes)
    adx_v, pdi, mdi = ind.adx(candles, 14)
    st_line, st_dir = ind.supertrend(candles)
    vwap = ind.vwap_session(candles)
    cci_v = ind.cci(candles)
    last = len(candles) - 1
    atr_pct = (atrs[last] / closes[last] * 100.0) if atrs[last] and closes[last] else None
    return {
        "latest": {
            "close": closes[last] if candles else None,
            "ema20": ind.r(e20[last]),
            "ema50": ind.r(e50[last]),
            "ema200": ind.r(e200[last]),
            "rsi14": ind.r(rs[last], 3),
            "atr14": ind.r(atrs[last]),
            "atr_pct": ind.r(atr_pct, 3),
            "macd": ind.r(macd_line[last]),
            "macd_signal": ind.r(macd_sig[last]),
            "macd_hist": ind.r(macd_hist[last]),
            "bb_mid": ind.r(bb_mid[last]),
            "bb_upper": ind.r(bb_up[last]),
            "bb_lower": ind.r(bb_lo[last]),
            "adx": ind.r(adx_v[last], 3),
            "plus_di": ind.r(pdi[last], 3),
            "minus_di": ind.r(mdi[last], 3),
            "supertrend": ind.r(st_line[last]),
            "supertrend_dir": st_dir[last],
            "vwap": ind.r(vwap[last]),
            "cci": ind.r(cci_v[last], 3),
        },
        "overlays": {
            "ema20": _series(times, e20),
            "ema50": _series(times, e50),
            "ema200": _series(times, e200),
            "bb_upper": _series(times, bb_up),
            "bb_lower": _series(times, bb_lo),
            "bb_mid": _series(times, bb_mid),
            "vwap": _series(times, vwap),
            "supertrend": _series(times, st_line),
        },
        "panels": {
            "rsi": _series(times, rs),
            "macd": _series(times, macd_line),
            "macd_signal": _series(times, macd_sig),
            "macd_hist": _series(times, macd_hist),
            "atr": _series(times, atrs),
            "adx": _series(times, adx_v),
            "cci": _series(times, cci_v),
        },
        "closed_bars_only": True,
    }


def trend_payload(candles: Sequence[Dict[str, Any]]) -> Dict[str, Any]:
    closes = [float(c["close"]) for c in candles]
    e20, e50, e200 = ind.ema(closes, 20), ind.ema(closes, 50), ind.ema(closes, 200)
    adx_v, pdi, mdi = ind.adx(candles, 14)
    st_line, st_dir = ind.supertrend(candles)
    last = len(candles) - 1
    slope, _, r2 = ind.linear_regression(closes[-80:] if len(closes) >= 80 else closes)
    slope_pct = slope / closes[last] * 100.0 if closes[last] else 0.0
    stack = "纠缠"
    if e20[last] and e50[last] and e200[last]:
        if e20[last] > e50[last] > e200[last]:
            stack = "多头排列"
        elif e20[last] < e50[last] < e200[last]:
            stack = "空头排列"
    direction = "上行" if slope_pct > 0.02 else "下行" if slope_pct < -0.02 else "走平"
    strength = "强" if (adx_v[last] or 0) >= 25 else "弱" if (adx_v[last] or 0) < 18 else "中"
    bias = "多头" if (st_dir[last] or 0) > 0 and stack == "多头排列" else "空头" if (st_dir[last] or 0) < 0 and stack == "空头排列" else "震荡/过渡"
    return {
        "bias": bias,
        "ema_stack": stack,
        "regression_direction": direction,
        "slope_pct_per_bar": ind.r(slope_pct, 5),
        "r2": ind.r(r2, 4),
        "adx": ind.r(adx_v[last], 3),
        "adx_strength": strength,
        "plus_di": ind.r(pdi[last], 3),
        "minus_di": ind.r(mdi[last], 3),
        "supertrend_dir": "多" if (st_dir[last] or 0) > 0 else "空" if (st_dir[last] or 0) < 0 else None,
        "close_vs_ema50": "上方" if e50[last] and closes[last] > e50[last] else "下方" if e50[last] else None,
        "lookback_bars": min(80, len(candles)),
    }


def structure_payload(candles: Sequence[Dict[str, Any]]) -> Dict[str, Any]:
    ms = market_structure(candles, 2, 2)
    sweeps = liquidity_sweeps(candles, ms["all_swings"])
    fvgs = fair_value_gaps(candles)
    obs = order_blocks(candles, ms["all_events"])
    zones = liquidity_zones(candles, ms["all_swings"])
    return {
        "trend": ms["trend"],
        "swings": ms["swings"],
        "events": ms["events"],
        "last_event": ms["last_event"],
        "sweeps": sweeps,
        "fvgs": fvgs,
        "order_blocks": obs,
        "liquidity": zones,
        "method": "摆动点左右各 2 根确认；BOS/CHoCH 仅在收盘突破后记录，不重绘。FVG 与订单块由 OHLC 计算。",
    }


def price_action_payload(candles: Sequence[Dict[str, Any]]) -> Dict[str, Any]:
    patterns = detect_patterns(candles)
    recent = patterns[-40:]
    counts: Dict[str, int] = {}
    for p in patterns:
        counts[p["label"]] = counts.get(p["label"], 0) + 1
    return {
        "recent": list(reversed(recent)),
        "counts": counts,
        "last_bar_patterns": [p for p in patterns if p["index"] == len(candles) - 1],
        "sample_bars": len(candles),
    }


def chart_payload(candles: Sequence[Dict[str, Any]]) -> Dict[str, Any]:
    bars = []
    for c in candles:
        bars.append({
            "time": int(c["open_time_ms"]) // 1000,
            "open": float(c["open"]),
            "high": float(c["high"]),
            "low": float(c["low"]),
            "close": float(c["close"]),
            "volume": float(c.get("volume_base") or 0.0),
        })
    return {"bars": bars}
