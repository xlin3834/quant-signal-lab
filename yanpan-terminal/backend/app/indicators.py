"""Causal technical indicators. Value at i uses only bars[0..i]."""
from __future__ import annotations

import math
from typing import Any, Dict, List, Optional, Sequence, Tuple

Num = Optional[float]


def r(v: Optional[float], nd: int = 6) -> Optional[float]:
    if v is None or not isinstance(v, (int, float)) or math.isnan(v) or math.isinf(v):
        return None
    return round(float(v), nd)


def sma(values: Sequence[float], period: int) -> List[Num]:
    n = len(values)
    out: List[Num] = [None] * n
    if period <= 0:
        return out
    total = 0.0
    for i, v in enumerate(values):
        total += v
        if i >= period:
            total -= values[i - period]
        if i >= period - 1:
            out[i] = total / period
    return out


def ema(values: Sequence[float], period: int) -> List[Num]:
    n = len(values)
    out: List[Num] = [None] * n
    if period <= 0 or n == 0:
        return out
    k = 2.0 / (period + 1.0)
    prev: Optional[float] = None
    for i, v in enumerate(values):
        if i < period - 1:
            continue
        if prev is None:
            prev = sum(values[:period]) / period
        else:
            prev = v * k + prev * (1.0 - k)
        out[i] = prev
    return out


def ema_optional(values: Sequence[Num], period: int) -> List[Num]:
    out: List[Num] = [None] * len(values)
    start = next((i for i, v in enumerate(values) if v is not None), None)
    if start is None:
        return out
    valid = [float(v) for v in values[start:] if v is not None]
    series = ema(valid, period)
    for j, val in enumerate(series):
        out[start + j] = val
    return out


def rsi(closes: Sequence[float], period: int = 14) -> List[Num]:
    n = len(closes)
    out: List[Num] = [None] * n
    if n <= period or period <= 0:
        return out
    gains = losses = 0.0
    for i in range(1, period + 1):
        d = closes[i] - closes[i - 1]
        if d >= 0:
            gains += d
        else:
            losses -= d
    avg_g, avg_l = gains / period, losses / period
    out[period] = 100.0 if avg_l == 0 else 100.0 - 100.0 / (1.0 + avg_g / avg_l)
    for i in range(period + 1, n):
        d = closes[i] - closes[i - 1]
        avg_g = (avg_g * (period - 1) + max(d, 0.0)) / period
        avg_l = (avg_l * (period - 1) + max(-d, 0.0)) / period
        out[i] = 100.0 if avg_l == 0 else 100.0 - 100.0 / (1.0 + avg_g / avg_l)
    return out


def true_ranges(candles: Sequence[Dict[str, Any]]) -> List[float]:
    out: List[float] = []
    prev_close: Optional[float] = None
    for c in candles:
        h, l = float(c["high"]), float(c["low"])
        if prev_close is None:
            out.append(h - l)
        else:
            out.append(max(h - l, abs(h - prev_close), abs(l - prev_close)))
        prev_close = float(c["close"])
    return out


def atr(candles: Sequence[Dict[str, Any]], period: int = 14) -> List[Num]:
    n = len(candles)
    out: List[Num] = [None] * n
    if n < period or period <= 0:
        return out
    tr = true_ranges(candles)
    prev = sum(tr[:period]) / period
    out[period - 1] = prev
    for i in range(period, n):
        prev = (prev * (period - 1) + tr[i]) / period
        out[i] = prev
    return out


def macd(closes: Sequence[float], fast: int = 12, slow: int = 26, signal: int = 9):
    ef, es = ema(closes, fast), ema(closes, slow)
    line: List[Num] = [None] * len(closes)
    for i in range(len(closes)):
        if ef[i] is not None and es[i] is not None:
            line[i] = ef[i] - es[i]
    sig = ema_optional(line, signal)
    hist: List[Num] = [None] * len(closes)
    for i in range(len(closes)):
        if line[i] is not None and sig[i] is not None:
            hist[i] = line[i] - sig[i]
    return line, sig, hist


def bollinger(closes: Sequence[float], period: int = 20, mult: float = 2.0):
    n = len(closes)
    mid: List[Num] = [None] * n
    upper: List[Num] = [None] * n
    lower: List[Num] = [None] * n
    for i in range(period - 1, n):
        window = closes[i - period + 1 : i + 1]
        m = sum(window) / period
        sd = math.sqrt(sum((x - m) ** 2 for x in window) / period)
        mid[i], upper[i], lower[i] = m, m + mult * sd, m - mult * sd
    return mid, upper, lower


def adx(candles: Sequence[Dict[str, Any]], period: int = 14):
    n = len(candles)
    adx_out: List[Num] = [None] * n
    pdi_out: List[Num] = [None] * n
    mdi_out: List[Num] = [None] * n
    if n <= period:
        return adx_out, pdi_out, mdi_out
    tr = true_ranges(candles)
    plus_dm = [0.0] * n
    minus_dm = [0.0] * n
    for i in range(1, n):
        up = float(candles[i]["high"]) - float(candles[i - 1]["high"])
        down = float(candles[i - 1]["low"]) - float(candles[i]["low"])
        plus_dm[i] = up if (up > down and up > 0) else 0.0
        minus_dm[i] = down if (down > up and down > 0) else 0.0
    sm_tr = sum(tr[1 : period + 1])
    sm_p = sum(plus_dm[1 : period + 1])
    sm_m = sum(minus_dm[1 : period + 1])
    dx_vals: List[Tuple[int, float]] = []
    for i in range(period, n):
        if i > period:
            sm_tr = sm_tr - sm_tr / period + tr[i]
            sm_p = sm_p - sm_p / period + plus_dm[i]
            sm_m = sm_m - sm_m / period + minus_dm[i]
        pdi = 100 * sm_p / sm_tr if sm_tr > 0 else 0.0
        mdi = 100 * sm_m / sm_tr if sm_tr > 0 else 0.0
        pdi_out[i], mdi_out[i] = pdi, mdi
        dx = 100 * abs(pdi - mdi) / (pdi + mdi) if (pdi + mdi) > 0 else 0.0
        dx_vals.append((i, dx))
    if len(dx_vals) < period:
        return adx_out, pdi_out, mdi_out
    first_idx = dx_vals[period - 1][0]
    adx_val = sum(v for _, v in dx_vals[:period]) / period
    adx_out[first_idx] = adx_val
    for idx, dx in dx_vals[period:]:
        adx_val = (adx_val * (period - 1) + dx) / period
        adx_out[idx] = adx_val
    return adx_out, pdi_out, mdi_out


def donchian(candles: Sequence[Dict[str, Any]], period: int = 20):
    n = len(candles)
    upper: List[Num] = [None] * n
    lower: List[Num] = [None] * n
    for i in range(period, n):
        window = candles[i - period : i]
        upper[i] = max(float(c["high"]) for c in window)
        lower[i] = min(float(c["low"]) for c in window)
    return upper, lower


def supertrend(candles: Sequence[Dict[str, Any]], period: int = 10, mult: float = 3.0):
    n = len(candles)
    atr_v = atr(candles, period)
    line: List[Num] = [None] * n
    direction: List[Optional[int]] = [None] * n
    final_upper: List[Num] = [None] * n
    final_lower: List[Num] = [None] * n
    for i in range(n):
        if atr_v[i] is None:
            continue
        hl2 = (float(candles[i]["high"]) + float(candles[i]["low"])) / 2.0
        basic_upper = hl2 + mult * float(atr_v[i])
        basic_lower = hl2 - mult * float(atr_v[i])
        prev_fu = final_upper[i - 1] if i else None
        prev_fl = final_lower[i - 1] if i else None
        prev_close = float(candles[i - 1]["close"]) if i else float(candles[i]["close"])
        fu = basic_upper if prev_fu is None or basic_upper < prev_fu or prev_close > prev_fu else prev_fu
        fl = basic_lower if prev_fl is None or basic_lower > prev_fl or prev_close < prev_fl else prev_fl
        final_upper[i], final_lower[i] = fu, fl
        close = float(candles[i]["close"])
        prev_dir = direction[i - 1] if i else 1
        if prev_dir == 1:
            direction[i] = -1 if close < fl else 1
        else:
            direction[i] = 1 if close > fu else -1
        line[i] = fl if direction[i] == 1 else fu
    return line, direction


def vwap_session(candles: Sequence[Dict[str, Any]]) -> List[Num]:
    out: List[Num] = [None] * len(candles)
    cur_day = None
    cum_pv = cum_v = 0.0
    for i, c in enumerate(candles):
        day = int(c["open_time_ms"]) // 86_400_000
        if day != cur_day:
            cur_day = day
            cum_pv = cum_v = 0.0
        tp = (float(c["high"]) + float(c["low"]) + float(c["close"])) / 3.0
        v = float(c.get("volume_base") or 0.0)
        cum_pv += tp * v
        cum_v += v
        out[i] = cum_pv / cum_v if cum_v > 0 else None
    return out


def cci(candles: Sequence[Dict[str, Any]], period: int = 20) -> List[Num]:
    n = len(candles)
    tp = [(float(c["high"]) + float(c["low"]) + float(c["close"])) / 3.0 for c in candles]
    out: List[Num] = [None] * n
    for i in range(period - 1, n):
        window = tp[i - period + 1 : i + 1]
        mean = sum(window) / period
        md = sum(abs(x - mean) for x in window) / period
        out[i] = (tp[i] - mean) / (0.015 * md) if md > 0 else 0.0
    return out


def linear_regression(values: Sequence[float]) -> Tuple[float, float, float]:
    n = len(values)
    if n < 2:
        return 0.0, (values[0] if values else 0.0), 0.0
    x_mean = (n - 1) / 2.0
    y_mean = sum(values) / n
    sxx = sum((i - x_mean) ** 2 for i in range(n))
    sxy = sum((i - x_mean) * (values[i] - y_mean) for i in range(n))
    slope = sxy / sxx if sxx else 0.0
    intercept = y_mean - slope * x_mean
    ss_tot = sum((y - y_mean) ** 2 for y in values)
    if ss_tot <= 0:
        return slope, intercept, 1.0
    ss_res = sum((values[i] - (intercept + slope * i)) ** 2 for i in range(n))
    return slope, intercept, max(0.0, 1.0 - ss_res / ss_tot)
