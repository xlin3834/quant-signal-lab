from __future__ import annotations

import asyncio
import os
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from .analysis import chart_payload, indicator_payload, price_action_payload, structure_payload, trend_payload
from .backtest import rank_key, run_backtest
from .config import ENABLE_LIVE_REFRESH, EXCHANGES, REFRESH_SECONDS, ROOT, SYMBOLS, TIMEFRAMES
from .live import comparable_open_interest, refresh_all
from .orderflow import book_imbalance, footprint_from_trades, summarize_trades
from .store import get_store
from .strategies import STRATEGIES, generate_signals

FRONTEND_DIST = ROOT / "frontend" / "dist"


def _round_field(value: Any, digits: int) -> Optional[float]:
    if value in (None, ""):
        return None
    try:
        return round(float(value), digits)
    except (TypeError, ValueError):
        return None


def _liquidation_view(row: Dict[str, Any]) -> Dict[str, Any]:
    out = dict(row)
    if "price" in out:
        out["price"] = _round_field(out.get("price"), 4)
    if "notional_usd_est" in out:
        out["notional_usd_est"] = _round_field(out.get("notional_usd_est"), 2)
    if "size" in out:
        out["size"] = _round_field(out.get("size"), 6)
    return out


def _iso_ms(ms: Optional[int]) -> Optional[str]:
    if not ms:
        return None
    return datetime.fromtimestamp(ms / 1000, tz=timezone.utc).isoformat()


async def _refresh_loop() -> None:
    store = get_store()
    while True:
        try:
            bundle = await asyncio.to_thread(refresh_all)
            store.apply_live_bundle(bundle)
        except Exception as exc:  # noqa: BLE001
            store.source_status["refresh_loop"] = {"ok": False, "error": str(exc), "asof": datetime.now(timezone.utc).isoformat()}
        await asyncio.sleep(REFRESH_SECONDS)


@asynccontextmanager
async def lifespan(app: FastAPI):
    store = get_store()
    task = None
    if ENABLE_LIVE_REFRESH:
        # First refresh in background so health stays available immediately.
        task = asyncio.create_task(_refresh_loop())
    yield
    if task:
        task.cancel()
        try:
            await task
        except asyncio.CancelledError:
            pass
    _ = store


app = FastAPI(title="研判终端", version="1.0.0", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


def _require_series(exchange: str, symbol: str, timeframe: str):
    if exchange not in EXCHANGES:
        raise HTTPException(400, "未知交易所")
    if symbol not in SYMBOLS:
        raise HTTPException(400, "未知标的")
    if timeframe not in TIMEFRAMES:
        raise HTTPException(400, "未知周期")
    store = get_store()
    rows = store.klines(exchange, symbol, timeframe, closed_only=True)
    if not rows:
        raise HTTPException(404, "该交易所/标的/周期暂无已收盘K线")
    return store, rows


def _data_stamp(store, exchange: str, symbol: str, timeframe: str, rows: List[Dict[str, Any]]) -> Dict[str, Any]:
    last = rows[-1] if rows else None
    live = store.source_status.get(exchange) or {}
    return {
        "exchange": exchange,
        "symbol": symbol,
        "timeframe": timeframe,
        "bars": len(rows),
        "last_closed_open_utc": _iso_ms(int(last["open_time_ms"])) if last else None,
        "last_source": last.get("source") if last else None,
        "snapshot_generated_at_utc": store.snapshot_generated_at,
        "history_fetched_at_utc": (store.history_report or {}).get("fetched_at_utc"),
        "live_refresh_at_utc": store.last_refresh_at,
        "live_ok": live.get("ok"),
        "live_error": live.get("error"),
        "closed_candles_only": True,
        "disclaimer": "研究展示，不构成投资建议。历史回测不代表未来收益。",
    }


@app.get("/api/health")
def health() -> Dict[str, Any]:
    store = get_store()
    sample = store.klines("bitget", "BTCUSDT", "1h", closed_only=True)
    return {
        "status": "ok" if sample else "degraded",
        "service": "yanpan-terminal",
        "snapshot_bars_btc_1h": len(store.snapshot_klines.get(("bitget", "BTCUSDT", "1h"), [])),
        "merged_closed_bars_btc_1h": len(sample),
        "snapshot_generated_at_utc": store.snapshot_generated_at,
        "history_fetched_at_utc": (store.history_report or {}).get("fetched_at_utc"),
        "live_refresh_at_utc": store.last_refresh_at,
        "source_status": store.source_status,
        "data_dir": str(store.data_dir),
        "time_utc": datetime.now(timezone.utc).isoformat(),
    }


@app.get("/api/meta")
def meta() -> Dict[str, Any]:
    store = get_store()
    return {
        "name": "研判终端",
        "symbols": SYMBOLS,
        "exchanges": EXCHANGES,
        "timeframes": TIMEFRAMES,
        "modules": ["市场总览", "K线图表", "指标衡量", "订单流", "裸K价格行为", "趋势跟踪", "市场结构", "资金费率与持仓量", "策略回测", "数据来源"],
        "snapshot_generated_at_utc": store.snapshot_generated_at,
        "history_fetched_at_utc": (store.history_report or {}).get("fetched_at_utc"),
        "live_refresh_at_utc": store.last_refresh_at,
        "source_status": store.source_status,
        "research_only": True,
        "order_placement": False,
    }


@app.get("/api/overview")
def overview(exchange: str = "bitget") -> Dict[str, Any]:
    store = get_store()
    cards = []
    for symbol in SYMBOLS:
        ticker = store.ticker(exchange, symbol) or store.ticker("gate", symbol)
        rows_4h = store.klines(exchange, symbol, "4h", closed_only=True) or store.klines("gate", symbol, "4h", closed_only=True)
        trend = trend_payload(rows_4h) if rows_4h else None
        ind = indicator_payload(rows_4h)["latest"] if rows_4h else None
        oi_live = store.live_oi.get((exchange, symbol))
        oi_snap = next((r for r in store.oi_snapshot if r["exchange"] == exchange and r["symbol"] == symbol), None)
        cards.append({
            "symbol": symbol,
            "ticker": ticker,
            "trend_4h": trend,
            "indicators_4h": ind,
            "oi": oi_live or ({
                "open_interest_usd": float(oi_snap["open_interest_usd"]) if oi_snap and oi_snap.get("open_interest_usd") else None,
                "funding_rate": float(oi_snap["current_funding_rate"]) if oi_snap and oi_snap.get("current_funding_rate") else None,
                "basis_bps": float(oi_snap["basis_bps"]) if oi_snap and oi_snap.get("basis_bps") else None,
                "source": "drive snapshot 2026-12-25",
                "asof": oi_snap.get("snapshot_utc") if oi_snap else None,
            } if oi_snap else None),
        })
    up = sum(1 for c in cards if (c.get("ticker") or {}).get("change_pct") is not None and c["ticker"]["change_pct"] > 0)
    down = sum(1 for c in cards if (c.get("ticker") or {}).get("change_pct") is not None and c["ticker"]["change_pct"] < 0)
    return {
        "exchange": exchange,
        "cards": cards,
        "breadth": {"up": up, "down": down, "total": len(cards)},
        "source_status": store.source_status,
        "snapshot_generated_at_utc": store.snapshot_generated_at,
        "live_refresh_at_utc": store.last_refresh_at,
        "history_fetched_at_utc": (store.history_report or {}).get("fetched_at_utc"),
        "note": "价格优先使用最近一次公开接口刷新；若刷新失败则回退到带时间戳的历史/快照，并标记 stale。",
    }


def _slice_series(points: List[Dict[str, Any]], start_ms: int) -> List[Dict[str, Any]]:
    return [p for p in points if int(p["time"]) >= start_ms]


@app.get("/api/chart")
def chart(
    exchange: str = "bitget",
    symbol: str = "BTCUSDT",
    timeframe: str = "1h",
    strategy: Optional[str] = None,
    limit: int = Query(180, ge=60, le=500),
):
    store, rows = _require_series(exchange, symbol, timeframe)
    indicators = indicator_payload(rows)
    structure = structure_payload(rows)
    visible = rows[-limit:]
    start_ms = int(visible[0]["open_time_ms"])
    payload = chart_payload(visible)
    markers = []
    if strategy:
        try:
            sigs = generate_signals(strategy, rows, store.funding_for(exchange, symbol))
        except KeyError:
            raise HTTPException(400, "未知策略")
        for s in sigs:
            if s["side"] == "flat" or int(s["time"]) < start_ms:
                continue
            markers.append({
                "time": int(s["time"]) // 1000,
                "position": "belowBar" if s["side"] == "long" else "aboveBar",
                "color": "#3dd68c" if s["side"] == "long" else "#f07178",
                "shape": "arrowUp" if s["side"] == "long" else "arrowDown",
                "text": "多" if s["side"] == "long" else "空",
            })
    for ev in structure["events"]:
        if int(ev["time"]) < start_ms:
            continue
        markers.append({
            "time": int(ev["time"]) // 1000,
            "position": "aboveBar" if ev["direction"] == "bearish" else "belowBar",
            "color": "#d4a017",
            "shape": "circle",
            "text": ev["type"],
        })
    overlays = {k: _slice_series(v, start_ms) for k, v in indicators["overlays"].items()}
    panels = {k: _slice_series(v, start_ms) for k, v in indicators["panels"].items()}
    stamp = _data_stamp(store, exchange, symbol, timeframe, rows)
    stamp["visible_bars"] = len(visible)
    stamp["visible_note"] = f"图表默认显示最近 {len(visible)} 根已收盘K线，指标在完整样本上计算后再截取可见区间。"
    return {
        "stamp": stamp,
        "bars": payload["bars"],
        "overlays": overlays,
        "panels": panels,
        "markers": markers[-40:],
        "latest": indicators["latest"],
    }


@app.get("/api/indicators")
def indicators(exchange: str = "bitget", symbol: str = "BTCUSDT", timeframe: str = "4h"):
    store, rows = _require_series(exchange, symbol, timeframe)
    return {"stamp": _data_stamp(store, exchange, symbol, timeframe, rows), **indicator_payload(rows)}


@app.get("/api/trend")
def trend(exchange: str = "bitget", symbol: str = "BTCUSDT", timeframe: str = "4h"):
    store, rows = _require_series(exchange, symbol, timeframe)
    multi = {}
    for tf in TIMEFRAMES:
        series = store.klines(exchange, symbol, tf, closed_only=True)
        multi[tf] = trend_payload(series) if series else {"available": False, "reason": "无已收盘K线"}
    return {"stamp": _data_stamp(store, exchange, symbol, timeframe, rows), "current": trend_payload(rows), "multi": multi}


@app.get("/api/structure")
def structure(exchange: str = "bitget", symbol: str = "BTCUSDT", timeframe: str = "4h"):
    store, rows = _require_series(exchange, symbol, timeframe)
    return {"stamp": _data_stamp(store, exchange, symbol, timeframe, rows), **structure_payload(rows)}


@app.get("/api/price-action")
def price_action(exchange: str = "bitget", symbol: str = "BTCUSDT", timeframe: str = "4h"):
    store, rows = _require_series(exchange, symbol, timeframe)
    return {"stamp": _data_stamp(store, exchange, symbol, timeframe, rows), **price_action_payload(rows)}


@app.get("/api/orderflow")
def orderflow(exchange: str = "bitget", symbol: str = "BTCUSDT"):
    store = get_store()
    trades = store.trades.get((exchange, symbol), [])
    book = store.orderbooks.get((exchange, symbol), [])
    snap = next((r for r in store.orderflow_snapshot if r["exchange"] == exchange and r["symbol"] == symbol), None)
    live_summary = summarize_trades(trades) if trades else None
    imbalance = book_imbalance(book, 10) if book else None
    footprint = footprint_from_trades(trades) if trades else [
        r for r in store.footprint_snapshot if r["exchange"] == exchange and r["symbol"] == symbol
    ]
    trade_source = "live public trades" if trades and store.last_refresh_at else "drive snapshot trades 2026-12-25"
    if trades and not store.last_refresh_at:
        trade_source = "drive snapshot trades 2026-12-25"
    return {
        "exchange": exchange,
        "symbol": symbol,
        "trade_source": trade_source,
        "book_source": "live L2" if store.last_refresh_at and book else "drive snapshot L2 2026-12-25",
        "live_refresh_at_utc": store.last_refresh_at,
        "snapshot_generated_at_utc": store.snapshot_generated_at,
        "summary": live_summary,
        "snapshot_summary": snap,
        "imbalance": imbalance,
        "footprint": footprint,
        "recent_trades": sorted(trades, key=lambda t: int(t.get("ts_ms") or 0), reverse=True)[:40],
        "gap": None if trades and book else "该交易所此标的的成交或盘口当前不可用，未用模拟数据填补。",
        "note": "K线本身不含 taker 买卖字段，因此历史K线CVD不可用。CVD 仅由公开逐笔成交累计。",
    }


@app.get("/api/derivatives")
def derivatives(symbol: str = "BTCUSDT"):
    store = get_store()
    oi_rows = []
    for ex in EXCHANGES:
        live = store.live_oi.get((ex, symbol))
        snap = next((r for r in store.oi_snapshot if r["exchange"] == ex and r["symbol"] == symbol), None)
        ticker = store.live_tickers.get((ex, symbol))
        oi_rows.append({
            "exchange": ex,
            "live": live,
            "comparable": comparable_open_interest(ex, symbol, live, ticker),
            "snapshot": snap,
            "ticker": ticker,
            "available": bool(live or snap),
        })
    funding = {}
    for ex in ("bitget", "okx"):
        funding[ex] = store.funding_for(ex, symbol)[-120:]
    for ex in ("gate", "hyperliquid"):
        funding[ex] = [
            {
                "exchange": r["exchange"],
                "symbol": r["symbol"],
                "funding_time_ms": int(r["funding_time_ms"]),
                "funding_rate": float(r["funding_rate"]),
            }
            for r in store.funding_snapshot if r["exchange"] == ex and r["symbol"] == symbol
        ]
    ls = [r for r in store.ls_ratios if r["symbol"] == symbol][-80:]
    liq = [_liquidation_view(r) for r in store.liquidations if r["symbol"] == symbol][-40:]
    return {
        "symbol": symbol,
        "oi": oi_rows,
        "oi_note": "各交易所原始持仓字段单位不同：Bitget 与 Hyperliquid 为币数量，OKX 的 oi 为合约张数，Gate 的 total_size 为合约张数。页面比较列统一换成美元名义，并同时列出币数量和原始口径。",
        "funding": funding,
        "long_short": ls,
        "liquidations": liq,
        "liquidation_note": "快照中的强平明细仅来自 OKX 与 Gate 公开接口。Bitget 与 Hyperliquid 无免鉴权历史强平，页面如实留空。名义金额按美元保留两位小数。",
        "live_refresh_at_utc": store.last_refresh_at,
        "snapshot_generated_at_utc": store.snapshot_generated_at,
        "defillama_stablecoins": store.defillama_stables[:12],
        "source_status": store.source_status,
    }


def _aggregate_strategy(strategy_id: str, timeframe: str) -> Dict[str, Any]:
    store = get_store()
    cache_key = f"{strategy_id}:{timeframe}"
    if cache_key in store.backtest_cache:
        return store.backtest_cache[cache_key]
    per_symbol = []
    all_trades = 0
    all_wins = 0
    nets = []
    pfs = []
    dds = []
    starts = []
    ends = []
    sources = set()
    for symbol in SYMBOLS:
        ex, rows, source = store.best_backtest_series(symbol, timeframe)
        if len(rows) < 60:
            per_symbol.append({"symbol": symbol, "available": False, "reason": "已收盘K线不足 60 根", "bars": len(rows)})
            continue
        funding = store.funding_for(ex, symbol) or store.funding_for("bitget", symbol) or store.funding_for("okx", symbol)
        result = run_backtest(rows, strategy_id, funding=funding)
        result["symbol"] = symbol
        result["exchange"] = ex
        result["history_source"] = source
        per_symbol.append(result)
        all_trades += result["trades"]
        all_wins += result["wins"]
        nets.append(result["net_return_pct"])
        if result["profit_factor"] is not None:
            pfs.append(result["profit_factor"])
        dds.append(result["max_drawdown_pct"])
        starts.append(result["start_utc"])
        ends.append(result["end_utc"])
        sources.add(f"{ex}:{source}")
    win_rate = (all_wins / all_trades * 100.0) if all_trades else None
    pfs_sorted = sorted(pfs)
    median_pf = pfs_sorted[len(pfs_sorted) // 2] if pfs_sorted else None
    nets_sorted = sorted(nets)
    median_net = nets_sorted[len(nets_sorted) // 2] if nets_sorted else None
    meta = next(s for s in STRATEGIES if s["id"] == strategy_id)
    agg = {
        "strategy_id": strategy_id,
        "strategy_name": meta["name"],
        "family": meta["family"],
        "rule": meta["rule"],
        "timeframe": timeframe,
        "symbols_tested": len([p for p in per_symbol if p.get("trades") is not None]),
        "trades": all_trades,
        "wins": all_wins,
        "win_rate": round(win_rate, 2) if win_rate is not None else None,
        "median_profit_factor": round(median_pf, 3) if median_pf is not None else None,
        "median_net_return_pct": round(median_net, 3) if median_net is not None else None,
        "worst_max_drawdown_pct": min(dds) if dds else None,
        "start_utc": min(starts) if starts else None,
        "end_utc": max(ends) if ends else None,
        "history_sources": sorted(sources),
        "per_symbol": [
            {
                "symbol": p.get("symbol"),
                "exchange": p.get("exchange"),
                "available": p.get("available", True),
                "reason": p.get("reason"),
                "sample_bars": p.get("sample_bars") or p.get("bars"),
                "trades": p.get("trades"),
                "win_rate": p.get("win_rate"),
                "profit_factor": p.get("profit_factor"),
                "net_return_pct": p.get("net_return_pct"),
                "max_drawdown_pct": p.get("max_drawdown_pct"),
                "start_utc": p.get("start_utc"),
                "end_utc": p.get("end_utc"),
                "insufficient": p.get("insufficient"),
            }
            for p in per_symbol
        ],
        "insufficient": all_trades < 20,
        "triggered": all_trades > 0,
        "note": "跨 8 个标的汇总。胜率为全部成交笔数的实际比例。排名优先样本充足，再比中位盈亏比。历史结果不代表未来。",
    }
    store.backtest_cache[cache_key] = agg
    return agg


@app.get("/api/strategies")
def strategies(timeframe: str = "4h"):
    if timeframe not in TIMEFRAMES:
        raise HTTPException(400, "未知周期")
    rows = [_aggregate_strategy(s["id"], timeframe) for s in STRATEGIES]
    ranked = sorted(rows, key=lambda r: rank_key({
        "trades": r["trades"],
        "profit_factor": r["median_profit_factor"],
        "net_return_pct": r["median_net_return_pct"] or 0.0,
    }), reverse=True)
    for i, row in enumerate(ranked, start=1):
        row["rank"] = i
    return {
        "timeframe": timeframe,
        "strategies": ranked,
        "catalog": STRATEGIES,
        "ranking_rule": "样本成交≥20 优先；其后按 8 标的中位盈亏比、再按中位净收益。不把规则评分写成胜率。",
        "costs": {"fee_rate_each_side": 0.0005, "slippage_each_side": 0.0002},
        "fill_rule": "已收盘K线产生信号，下一根开盘成交，无未来函数。",
    }


@app.get("/api/backtest")
def backtest(strategy: str = "ema_cross_20_50", symbol: str = "BTCUSDT", timeframe: str = "4h", exchange: Optional[str] = None):
    store = get_store()
    if strategy not in {s["id"] for s in STRATEGIES}:
        raise HTTPException(400, "未知策略")
    if symbol not in SYMBOLS or timeframe not in TIMEFRAMES:
        raise HTTPException(400, "参数无效")
    if exchange:
        rows = store.klines(exchange, symbol, timeframe, closed_only=True)
        source = f"{exchange} merged public history"
        ex = exchange
    else:
        ex, rows, source = store.best_backtest_series(symbol, timeframe)
    if len(rows) < 60:
        raise HTTPException(404, "已收盘K线不足，无法回测")
    funding = store.funding_for(ex, symbol) or store.funding_for("bitget", symbol)
    result = run_backtest(rows, strategy, funding=funding)
    result["symbol"] = symbol
    result["exchange"] = ex
    result["timeframe"] = timeframe
    result["history_source"] = source
    result["history_fetched_at_utc"] = (store.history_report or {}).get("fetched_at_utc")
    result["snapshot_generated_at_utc"] = store.snapshot_generated_at
    return result


@app.get("/api/sources")
def sources():
    store = get_store()
    verified = [s for s in store.intel_sources if s.get("name") and "结论性说明" not in str(s.get("verification_status", ""))]
    return {
        "snapshot_generated_at_utc": store.snapshot_generated_at,
        "history_report": store.history_report,
        "live_refresh_at_utc": store.last_refresh_at,
        "source_status": store.source_status,
        "quality_report": store.quality_report,
        "intel_source_count": len(verified),
        "intel_sources": [
            {"category": s.get("category"), "name": s.get("name"), "url": s.get("url"), "credibility": s.get("credibility")}
            for s in verified
        ],
        "gaps": [
            "Binance Futures 与 Bybit 在快照采集时分别返回 451/403，本站不补造其数据。",
            "Bitget 与 Hyperliquid 无免鉴权历史强平明细。",
            "K线无 taker 字段，历史K线CVD不可用；订单流CVD来自公开逐笔。",
            "Drive 快照 1h 仅约 12 天，回测改用另行抓取的更长公开历史，并在结果中标注来源与区间。",
        ],
        "data_dir": str(store.data_dir),
    }


@app.post("/api/refresh")
def refresh_now():
    store = get_store()
    bundle = refresh_all()
    store.apply_live_bundle(bundle)
    return {"ok": True, "refreshed_at": bundle["refreshed_at"], "source_status": bundle["source_status"]}


if FRONTEND_DIST.exists():
    app.mount("/assets", StaticFiles(directory=FRONTEND_DIST / "assets"), name="assets")

    @app.get("/{full_path:path}")
    def spa(full_path: str):
        candidate = FRONTEND_DIST / full_path
        if full_path and candidate.exists() and candidate.is_file():
            return FileResponse(candidate)
        return FileResponse(FRONTEND_DIST / "index.html")
else:
    @app.get("/")
    def root_fallback():
        return {"service": "yanpan-terminal", "frontend": "not built", "health": "/api/health"}
