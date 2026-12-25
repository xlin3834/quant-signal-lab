"""Closed-candle backtester. Signal on bar i close, fill on bar i+1 open. No look-ahead."""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Sequence

from .config import FEE_RATE, SLIPPAGE_RATE
from .strategies import generate_signals, strategy_meta


def _iso(ms: int) -> str:
    return datetime.fromtimestamp(ms / 1000, tz=timezone.utc).isoformat()


def _apply_cost(price: float, side: str, is_entry: bool) -> float:
    slip = SLIPPAGE_RATE
    if side == "long":
        return price * (1 + slip) if is_entry else price * (1 - slip)
    return price * (1 - slip) if is_entry else price * (1 + slip)


def run_backtest(
    candles: Sequence[Dict[str, Any]],
    strategy_id: str,
    funding: Optional[Sequence[Dict[str, Any]]] = None,
    fee_rate: float = FEE_RATE,
    slippage_rate: float = SLIPPAGE_RATE,
) -> Dict[str, Any]:
    meta = strategy_meta(strategy_id)
    n = len(candles)
    empty = {
        "strategy_id": strategy_id,
        "strategy_name": meta["name"],
        "sample_bars": n,
        "trades": 0,
        "wins": 0,
        "losses": 0,
        "win_rate": None,
        "profit_factor": None,
        "net_return_pct": 0.0,
        "max_drawdown_pct": 0.0,
        "start_utc": _iso(int(candles[0]["open_time_ms"])) if candles else None,
        "end_utc": _iso(int(candles[-1]["open_time_ms"])) if candles else None,
        "fee_rate": fee_rate,
        "slippage_rate": slippage_rate,
        "trade_list": [],
        "equity_curve": [],
        "signals": [],
        "note": "样本不足，未产生交易。" if n < 60 else "无交易。",
        "insufficient": n < 60,
    }
    if n < 60:
        return empty

    signals = generate_signals(strategy_id, candles, funding)
    by_index: Dict[int, List[Dict[str, Any]]] = {}
    for s in signals:
        by_index.setdefault(int(s["index"]), []).append(s)

    equity = 1.0
    peak = 1.0
    max_dd = 0.0
    position = 0  # 1 long, -1 short
    entry_px = 0.0
    entry_i = 0
    stop = target = None
    trades: List[Dict[str, Any]] = []
    curve = [{"time": int(candles[0]["open_time_ms"]), "equity": 1.0}]
    hold_limit = 9 if strategy_id == "funding_extreme" else None

    def close_pos(i: int, raw_price: float, reason: str) -> None:
        nonlocal equity, peak, max_dd, position, entry_px, stop, target
        if position == 0:
            return
        side = "long" if position > 0 else "short"
        fill = _apply_cost(raw_price, side, is_entry=False)
        # override slippage with caller value
        if slippage_rate != SLIPPAGE_RATE:
            if side == "long":
                fill = raw_price * (1 - slippage_rate)
            else:
                fill = raw_price * (1 + slippage_rate)
        ret = (fill - entry_px) / entry_px if position > 0 else (entry_px - fill) / entry_px
        ret -= fee_rate * 2
        equity *= 1.0 + ret
        peak = max(peak, equity)
        dd = (equity - peak) / peak
        max_dd = min(max_dd, dd)
        trades.append({
            "side": side,
            "entry_time": int(candles[entry_i]["open_time_ms"]),
            "exit_time": int(candles[i]["open_time_ms"]),
            "entry_price": round(entry_px, 8),
            "exit_price": round(fill, 8),
            "return_pct": round(ret * 100.0, 4),
            "reason": reason,
            "bars_held": i - entry_i,
        })
        position = 0
        stop = target = None
        curve.append({"time": int(candles[i]["open_time_ms"]), "equity": round(equity, 6)})

    def open_pos(i: int, side: str, atr: Optional[float], sig: Dict[str, Any]) -> None:
        nonlocal position, entry_px, entry_i, stop, target
        raw = float(candles[i]["open"])
        fill_side = "long" if side == "long" else "short"
        fill = raw * (1 + slippage_rate) if fill_side == "long" else raw * (1 - slippage_rate)
        position = 1 if side == "long" else -1
        entry_px = fill
        entry_i = i
        atr_v = float(atr) if atr else raw * 0.01
        if strategy_id == "liquidity_sweep" and sig.get("stop_ref") is not None:
            if side == "long":
                stop = float(sig["stop_ref"]) - 0.2 * atr_v
                target = fill + 2.0 * atr_v
            else:
                stop = float(sig["stop_ref"]) + 0.2 * atr_v
                target = fill - 2.0 * atr_v
        elif strategy_id in {"rsi_reversion", "bollinger_reversion", "engulfing_ema"}:
            stop = fill - 1.5 * atr_v if side == "long" else fill + 1.5 * atr_v
            target = fill + 2.5 * atr_v if side == "long" else fill - 2.5 * atr_v
        elif strategy_id in {"ema_cross_20_50", "macd_cross"}:
            stop = fill - 2.0 * atr_v if side == "long" else fill + 2.0 * atr_v
            target = fill + 3.0 * atr_v if side == "long" else fill - 3.0 * atr_v
        else:
            stop = fill - 2.0 * atr_v if side == "long" else fill + 2.0 * atr_v
            target = None

    pending: Optional[Dict[str, Any]] = None
    for i in range(n):
        # manage open position on this closed bar using high/low after entry bar
        if position != 0 and i > entry_i:
            hi, lo, cl = float(candles[i]["high"]), float(candles[i]["low"]), float(candles[i]["close"])
            hit_stop = stop is not None and ((position > 0 and lo <= stop) or (position < 0 and hi >= stop))
            hit_tgt = target is not None and ((position > 0 and hi >= target) or (position < 0 and lo <= target))
            if hit_stop and hit_tgt:
                # conservative: assume stop first
                close_pos(i, float(stop), "止损（同根同时触及止盈，按止损计）")
            elif hit_stop:
                close_pos(i, float(stop), "止损")
            elif hit_tgt:
                close_pos(i, float(target), "止盈")
            elif hold_limit is not None and (i - entry_i) >= hold_limit:
                close_pos(i, cl, "持仓到期")

        # execute pending signal at this bar open
        if pending is not None and i == pending["index"] + 1:
            side = pending["side"]
            if side == "flat":
                if position != 0:
                    close_pos(i, float(candles[i]["open"]), pending["reason"])
            elif side == "long":
                if position < 0:
                    close_pos(i, float(candles[i]["open"]), "反向信号平空")
                if position == 0:
                    open_pos(i, "long", pending.get("atr"), pending)
            elif side == "short":
                if position > 0:
                    close_pos(i, float(candles[i]["open"]), "反向信号平多")
                if position == 0:
                    open_pos(i, "short", pending.get("atr"), pending)
            pending = None

        if i in by_index and i < n - 1:
            # last signal on the bar wins; ignore if it would fill beyond sample
            pending = by_index[i][-1]

    if position != 0:
        close_pos(n - 1, float(candles[-1]["close"]), "样本结束平仓")

    wins = [t for t in trades if t["return_pct"] > 0]
    losses = [t for t in trades if t["return_pct"] <= 0]
    gross_win = sum(t["return_pct"] for t in wins)
    gross_loss = abs(sum(t["return_pct"] for t in losses))
    pf = (gross_win / gross_loss) if gross_loss > 0 else (None if not wins else None)
    if gross_loss == 0 and gross_win > 0:
        pf = None  # undefined / infinite; do not invent a number
    win_rate = (len(wins) / len(trades) * 100.0) if trades else None
    return {
        "strategy_id": strategy_id,
        "strategy_name": meta["name"],
        "family": meta["family"],
        "rule": meta["rule"],
        "sample_bars": n,
        "trades": len(trades),
        "wins": len(wins),
        "losses": len(losses),
        "win_rate": round(win_rate, 2) if win_rate is not None else None,
        "profit_factor": round(pf, 3) if pf is not None else None,
        "profit_factor_note": "无亏损交易，盈亏比无法定义" if trades and gross_loss == 0 else None,
        "net_return_pct": round((equity - 1.0) * 100.0, 3),
        "max_drawdown_pct": round(max_dd * 100.0, 3),
        "start_utc": _iso(int(candles[0]["open_time_ms"])),
        "end_utc": _iso(int(candles[-1]["open_time_ms"])),
        "fee_rate": fee_rate,
        "slippage_rate": slippage_rate,
        "round_trip_cost_pct": round((fee_rate + slippage_rate) * 2 * 100.0, 4),
        "trade_list": trades[-80:],
        "equity_curve": curve,
        "signals": [
            {"time": s["time"], "side": s["side"], "reason": s["reason"], "price": s["price"]}
            for s in signals[-120:]
        ],
        "note": "仅使用已收盘 K 线；信号在收盘确认，下一根开盘成交；计入手续费与滑点。历史结果不代表未来。",
        "insufficient": len(trades) < 20,
        "fill_rule": "信号K线收盘确认，下一根开盘价成交",
    }


def rank_key(row: Dict[str, Any]) -> tuple:
    trades = row.get("trades") or 0
    pf = row.get("profit_factor")
    net = row.get("net_return_pct") or 0.0
    # Prefer adequate samples, then profit factor, then net return.
    adequate = 1 if trades >= 20 else 0
    pf_v = pf if isinstance(pf, (int, float)) else -1.0
    return (adequate, pf_v, net, trades)
