"""Widely recognized systematic strategies. Signals use closed bars only."""
from __future__ import annotations

from typing import Any, Dict, List, Optional, Sequence

from . import indicators as ind
from .price_action import detect_patterns
from .structure import find_swings, liquidity_sweeps, market_structure

Signal = Dict[str, Any]


STRATEGIES: List[Dict[str, str]] = [
    {
        "id": "ema_cross_20_50",
        "name": "EMA20/50 均线交叉",
        "family": "趋势跟踪",
        "rule": "EMA20 上穿 EMA50 做多，下穿做空；反向交叉平仓。止损 2×ATR，止盈 3×ATR。",
    },
    {
        "id": "macd_cross",
        "name": "MACD 金叉死叉",
        "family": "趋势跟踪",
        "rule": "MACD 线上穿信号线做多，下穿做空；反向交叉平仓。止损 2×ATR，止盈 3×ATR。",
    },
    {
        "id": "rsi_reversion",
        "name": "RSI 超买超卖回归",
        "family": "均值回归",
        "rule": "RSI(14)<30 做多，RSI>70 做空；回到 50 附近平仓。止损 1.5×ATR。",
    },
    {
        "id": "bollinger_reversion",
        "name": "布林带回归",
        "family": "均值回归",
        "rule": "收盘跌破下轨后重新站回带内做多；升破上轨后回到带内做空。目标中轨，止损 1.5×ATR。",
    },
    {
        "id": "bollinger_breakout",
        "name": "布林带突破",
        "family": "突破",
        "rule": "收盘升破上轨做多，跌破下轨做空；回到中轨平仓。止损 2×ATR。",
    },
    {
        "id": "donchian_20",
        "name": "唐奇安 20 通道突破",
        "family": "突破 / 海龟",
        "rule": "收盘突破前 20 根最高价做多，跌破前 20 根最低价做空；反向突破平仓。止损 2×ATR。",
    },
    {
        "id": "supertrend",
        "name": "Supertrend(10,3)",
        "family": "趋势跟踪",
        "rule": "Supertrend 翻多做多，翻空做空；反向翻转平仓。",
    },
    {
        "id": "adx_di",
        "name": "ADX + DI 趋势",
        "family": "趋势跟踪",
        "rule": "ADX(14)>25 且 +DI 上穿 -DI 做多，-DI 上穿 +DI 做空；ADX 回落或反向交叉平仓。",
    },
    {
        "id": "engulfing_ema",
        "name": "吞没形态 + EMA50 过滤",
        "family": "裸K价格行为",
        "rule": "看涨吞没且收盘在 EMA50 上方做多；看跌吞没且收盘在 EMA50 下方做空。止损 1.5×ATR，止盈 2.5×ATR。",
    },
    {
        "id": "bos_continuation",
        "name": "BOS 结构延续",
        "family": "市场结构",
        "rule": "已确认摆动后出现同向 BOS 则顺势开仓；出现反向 CHoCH/MSS 平仓。止损 2×ATR。",
    },
    {
        "id": "liquidity_sweep",
        "name": "流动性扫荡反转",
        "family": "市场结构",
        "rule": "下影刺破已确认前低且收盘收回做多；上影刺破已确认前高且收盘收回做空。止损放在扫荡影线外 0.2×ATR，止盈 2×ATR。",
    },
    {
        "id": "funding_extreme",
        "name": "资金费率极端反向",
        "family": "资金费率",
        "rule": "最近已结算资金费率 ≥ +0.05% 做空，≤ -0.05% 做多；费率回到 ±0.01% 内或持仓满 9 根 K 线平仓。仅在有真实费率历史的区间交易。",
    },
]


def _cross_up(a: Optional[float], b: Optional[float], pa: Optional[float], pb: Optional[float]) -> bool:
    return a is not None and b is not None and pa is not None and pb is not None and pa <= pb and a > b


def _cross_dn(a: Optional[float], b: Optional[float], pa: Optional[float], pb: Optional[float]) -> bool:
    return a is not None and b is not None and pa is not None and pb is not None and pa >= pb and a < b


def generate_signals(
    strategy_id: str,
    candles: Sequence[Dict[str, Any]],
    funding: Optional[Sequence[Dict[str, Any]]] = None,
) -> List[Signal]:
    n = len(candles)
    closes = [float(c["close"]) for c in candles]
    atrs = ind.atr(candles, 14)
    signals: List[Signal] = []

    def add(i: int, side: str, reason: str, **extra: Any) -> None:
        signals.append({
            "index": i,
            "time": int(candles[i]["open_time_ms"]),
            "side": side,
            "reason": reason,
            "price": closes[i],
            "atr": atrs[i],
            **extra,
        })

    if strategy_id == "ema_cross_20_50":
        e20, e50 = ind.ema(closes, 20), ind.ema(closes, 50)
        for i in range(1, n):
            if _cross_up(e20[i], e50[i], e20[i - 1], e50[i - 1]):
                add(i, "long", "EMA20 上穿 EMA50")
            elif _cross_dn(e20[i], e50[i], e20[i - 1], e50[i - 1]):
                add(i, "short", "EMA20 下穿 EMA50")
    elif strategy_id == "macd_cross":
        line, sig, _ = ind.macd(closes)
        for i in range(1, n):
            if _cross_up(line[i], sig[i], line[i - 1], sig[i - 1]):
                add(i, "long", "MACD 金叉")
            elif _cross_dn(line[i], sig[i], line[i - 1], sig[i - 1]):
                add(i, "short", "MACD 死叉")
    elif strategy_id == "rsi_reversion":
        rs = ind.rsi(closes, 14)
        for i in range(1, n):
            if rs[i] is None or rs[i - 1] is None:
                continue
            if rs[i - 1] >= 30 and rs[i] < 30:
                add(i, "long", "RSI 跌破 30")
            elif rs[i - 1] <= 70 and rs[i] > 70:
                add(i, "short", "RSI 升破 70")
            elif rs[i - 1] < 50 <= rs[i] or rs[i - 1] > 50 >= rs[i]:
                add(i, "flat", "RSI 回到 50")
    elif strategy_id == "bollinger_reversion":
        mid, up, lo = ind.bollinger(closes)
        for i in range(1, n):
            if None in (mid[i], up[i], lo[i], mid[i - 1], up[i - 1], lo[i - 1]):
                continue
            if closes[i - 1] < lo[i - 1] and closes[i] >= lo[i]:
                add(i, "long", "跌破下轨后收回")
            elif closes[i - 1] > up[i - 1] and closes[i] <= up[i]:
                add(i, "short", "升破上轨后收回")
            elif (closes[i - 1] < mid[i - 1] <= closes[i]) or (closes[i - 1] > mid[i - 1] >= closes[i]):
                add(i, "flat", "回到中轨")
    elif strategy_id == "bollinger_breakout":
        mid, up, lo = ind.bollinger(closes)
        for i in range(1, n):
            if None in (up[i], lo[i], mid[i]):
                continue
            if closes[i] > up[i] and (up[i - 1] is None or closes[i - 1] <= up[i - 1]):
                add(i, "long", "收盘升破布林上轨")
            elif closes[i] < lo[i] and (lo[i - 1] is None or closes[i - 1] >= lo[i - 1]):
                add(i, "short", "收盘跌破布林下轨")
            elif mid[i] is not None and mid[i - 1] is not None and ((closes[i - 1] > mid[i - 1] >= closes[i]) or (closes[i - 1] < mid[i - 1] <= closes[i])):
                add(i, "flat", "回到中轨")
    elif strategy_id == "donchian_20":
        up, lo = ind.donchian(candles, 20)
        for i in range(n):
            if up[i] is None or lo[i] is None:
                continue
            if closes[i] > up[i]:
                add(i, "long", "突破 20 周期高点")
            elif closes[i] < lo[i]:
                add(i, "short", "跌破 20 周期低点")
    elif strategy_id == "supertrend":
        _, direction = ind.supertrend(candles, 10, 3.0)
        for i in range(1, n):
            if direction[i] is None or direction[i - 1] is None:
                continue
            if direction[i - 1] <= 0 and direction[i] > 0:
                add(i, "long", "Supertrend 翻多")
            elif direction[i - 1] >= 0 and direction[i] < 0:
                add(i, "short", "Supertrend 翻空")
    elif strategy_id == "adx_di":
        adx_v, pdi, mdi = ind.adx(candles, 14)
        for i in range(1, n):
            if None in (adx_v[i], pdi[i], mdi[i], pdi[i - 1], mdi[i - 1]):
                continue
            if adx_v[i] > 25 and _cross_up(pdi[i], mdi[i], pdi[i - 1], mdi[i - 1]):
                add(i, "long", "ADX>25 且 +DI 上穿 -DI")
            elif adx_v[i] > 25 and _cross_dn(pdi[i], mdi[i], pdi[i - 1], mdi[i - 1]):
                add(i, "short", "ADX>25 且 -DI 上穿 +DI")
            elif adx_v[i] < 20:
                add(i, "flat", "ADX 回落至 20 下方")
    elif strategy_id == "engulfing_ema":
        e50 = ind.ema(closes, 50)
        patterns = detect_patterns(candles)
        by_i = {}
        for p in patterns:
            by_i.setdefault(p["index"], []).append(p)
        for i, items in by_i.items():
            if e50[i] is None:
                continue
            names = {p["name"] for p in items}
            if "bullish_engulfing" in names and closes[i] > e50[i]:
                add(i, "long", "看涨吞没且站上 EMA50")
            elif "bearish_engulfing" in names and closes[i] < e50[i]:
                add(i, "short", "看跌吞没且跌破 EMA50")
    elif strategy_id == "bos_continuation":
        ms = market_structure(candles, 2, 2)
        for ev in ms["all_events"]:
            if ev["type"] == "BOS" and ev["direction"] == "bullish":
                add(ev["index"], "long", ev["label"])
            elif ev["type"] == "BOS" and ev["direction"] == "bearish":
                add(ev["index"], "short", ev["label"])
            elif ev["type"] == "CHoCH":
                add(ev["index"], "flat", ev["label"])
    elif strategy_id == "liquidity_sweep":
        swings = find_swings(candles, 2, 2)
        for sw in liquidity_sweeps(candles, swings):
            extra = {"stop_ref": sw["wick"]}
            if sw["direction"] == "bullish":
                add(sw["index"], "long", sw["label"], **extra)
            else:
                add(sw["index"], "short", sw["label"], **extra)
    elif strategy_id == "funding_extreme":
        if not funding:
            return []
        rates = sorted(funding, key=lambda x: int(x["funding_time_ms"]))
        j = 0
        last_rate = None
        last_time = None
        for i, c in enumerate(candles):
            t = int(c["open_time_ms"])
            while j < len(rates) and int(rates[j]["funding_time_ms"]) <= t:
                last_rate = float(rates[j]["funding_rate"])
                last_time = int(rates[j]["funding_time_ms"])
                j += 1
            if last_rate is None:
                continue
            prev_rate = None
            if i > 0:
                # Use the rate known at the previous closed bar; emit only on regime change.
                t_prev = int(candles[i - 1]["open_time_ms"])
                prev_candidates = [float(x["funding_rate"]) for x in rates if int(x["funding_time_ms"]) <= t_prev]
                prev_rate = prev_candidates[-1] if prev_candidates else None
            regime = "short" if last_rate >= 0.0005 else "long" if last_rate <= -0.0005 else "flat" if abs(last_rate) <= 0.0001 else "hold"
            prev_regime = None
            if prev_rate is not None:
                prev_regime = "short" if prev_rate >= 0.0005 else "long" if prev_rate <= -0.0005 else "flat" if abs(prev_rate) <= 0.0001 else "hold"
            if regime == prev_regime:
                continue
            if regime == "short":
                add(i, "short", f"资金费率极端偏多 {last_rate:.6f}", funding_rate=last_rate, funding_time=last_time)
            elif regime == "long":
                add(i, "long", f"资金费率极端偏空 {last_rate:.6f}", funding_rate=last_rate, funding_time=last_time)
            elif regime == "flat":
                add(i, "flat", "资金费率回到中性", funding_rate=last_rate, funding_time=last_time)
    return signals


def strategy_meta(strategy_id: str) -> Dict[str, str]:
    for item in STRATEGIES:
        if item["id"] == strategy_id:
            return item
    raise KeyError(strategy_id)
