from __future__ import annotations

from backend.app.backtest import run_backtest
from backend.app.indicators import ema, rsi
from backend.app.strategies import generate_signals
from backend.app.structure import find_swings, market_structure


def _candles(n: int = 120, start: float = 100.0):
    rows = []
    px = start
    t0 = 1_700_000_000_000
    for i in range(n):
        drift = 0.4 if i % 7 < 4 else -0.25
        o = px
        c = px + drift
        h = max(o, c) + 0.3
        l = min(o, c) - 0.3
        rows.append({
            "open_time_ms": t0 + i * 3_600_000,
            "open": o, "high": h, "low": l, "close": c, "volume_base": 10 + i,
        })
        px = c
    return rows


def test_ema_is_causal():
    closes = [float(i) for i in range(1, 40)]
    a = ema(closes, 5)
    b = ema(closes[:-1], 5)
    assert a[-2] == b[-1]


def test_rsi_bounds():
    closes = [100 + (i % 5) for i in range(40)]
    vals = [v for v in rsi(closes, 14) if v is not None]
    assert vals
    assert all(0 <= v <= 100 for v in vals)


def test_swing_confirm_after_right_bars():
    rows = _candles(30)
    swings = find_swings(rows, 2, 2)
    assert swings
    assert all(s["confirm_index"] == s["index"] + 2 for s in swings)


def test_structure_events_use_close():
    rows = _candles(80)
    ms = market_structure(rows)
    assert "trend" in ms
    for ev in ms["all_events"]:
        assert ev["index"] < len(rows)


def test_backtest_no_lookahead_and_costs():
    rows = _candles(160)
    result = run_backtest(rows, "ema_cross_20_50")
    assert result["sample_bars"] == 160
    assert result["fee_rate"] == 0.0005
    assert result["slippage_rate"] == 0.0002
    for trade in result["trade_list"]:
        assert trade["exit_time"] >= trade["entry_time"]
        # entry is next bar after a signal; never before sample start
        assert trade["entry_time"] >= rows[0]["open_time_ms"]


def test_signals_do_not_use_future_bar():
    rows = _candles(100)
    full = generate_signals("macd_cross", rows)
    partial = generate_signals("macd_cross", rows[:-1])
    full_cut = [s for s in full if s["index"] < 99]
    assert [(s["index"], s["side"]) for s in full_cut] == [(s["index"], s["side"]) for s in partial]
