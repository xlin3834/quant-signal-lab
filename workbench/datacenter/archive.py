"""Build hourly and daily archive files from the local database and existing engines."""
from __future__ import annotations

import json
from datetime import datetime, timezone

from workbench.datacenter.config import CORE_SYMBOLS
from workbench.datacenter.db import completeness_rate, coverage, kv_get, kv_set, session, sources, utc_now
from workbench.datacenter.files import rows_from_query, write_json, write_markdown, write_table
from workbench.engine_path import PACKAGE  # noqa: F401
from workbench.store import load_settings, presets_public


def _cursor(conn, key, default=0):
    value = kv_get(conn, key, default)
    try:
        return int(value)
    except (TypeError, ValueError):
        return default


def _completeness(rows, expected=None):
    if not rows:
        return 0.0
    if not expected:
        return 1.0
    return round(min(1.0, len(rows) / expected), 4)


def build_hourly_files() -> list[dict]:
    artifacts = []
    with session() as conn:
        for symbol in CORE_SYMBOLS:
            for interval in ("15m", "1H"):
                last = _cursor(conn, f"cursor:candles:{symbol}:{interval}")
                rows = rows_from_query(
                    conn,
                    """SELECT ts, open, high, low, close, volume, quote_volume
                       FROM candles WHERE exchange='bitget' AND symbol=? AND timeframe=? AND ts>?
                       ORDER BY ts""",
                    (symbol, interval, last),
                )
                files = write_table(rows, "candles", "bitget", symbol, interval, "01", ("parquet", "csv"))
                for item in files:
                    item.update(dataset="candles", exchange="bitget", symbol=symbol, timeframe=interval,
                                category="01", completeness=_completeness(rows), gap_note=None if rows else "本小时没有新的已收盘增量")
                artifacts.extend(files)
                if rows:
                    kv_set(conn, f"cursor:candles:{symbol}:{interval}", rows[-1]["ts"])

            last = _cursor(conn, f"cursor:trades:{symbol}")
            trades = rows_from_query(
                conn,
                "SELECT trade_id, ts, price, size, side FROM trades WHERE exchange='bitget' AND symbol=? AND ts>? ORDER BY ts",
                (symbol, last),
            )
            files = write_table(trades, "trades", "bitget", symbol, "tick", "02", ("parquet", "csv"))
            for item in files:
                item.update(dataset="trades", exchange="bitget", symbol=symbol, timeframe="tick",
                            category="02", completeness=_completeness(trades), gap_note=None if trades else "本小时没有新成交")
            artifacts.extend(files)
            books = rows_from_query(
                conn,
                "SELECT ts, bids, asks FROM orderbook WHERE exchange='bitget' AND symbol=? ORDER BY ts DESC LIMIT 20",
                (symbol,),
            )
            files = write_table(books, "orderbook", "bitget", symbol, "snapshot", "02", ("json",))
            for item in files:
                item.update(dataset="orderbook", exchange="bitget", symbol=symbol, timeframe="snapshot",
                            category="02", completeness=_completeness(books), gap_note=None if books else "没有订单簿快照")
            artifacts.extend(files)
            if trades:
                kv_set(conn, f"cursor:trades:{symbol}", trades[-1]["ts"])

            last = _cursor(conn, f"cursor:orderflow:{symbol}")
            flow = rows_from_query(
                conn,
                """SELECT bucket_ts, buy_volume, sell_volume, buy_count, sell_count, delta
                   FROM orderflow WHERE exchange='bitget' AND symbol=? AND bucket_ts>? ORDER BY bucket_ts""",
                (symbol, last),
            )
            files = write_table(flow, "orderflow", "bitget", symbol, "1m", "03", ("parquet", "csv"))
            for item in files:
                item.update(dataset="orderflow", exchange="bitget", symbol=symbol, timeframe="1m",
                            category="03", completeness=_completeness(flow), gap_note=None if flow else "本小时没有新的订单流桶")
            artifacts.extend(files)
            prints = rows_from_query(
                conn,
                """SELECT bucket_ts, price, buy_volume, sell_volume FROM footprint
                   WHERE exchange='bitget' AND symbol=? AND bucket_ts>? ORDER BY bucket_ts, price""",
                (symbol, last),
            )
            files = write_table(prints, "footprint", "bitget", symbol, "1m", "03", ("parquet",))
            for item in files:
                item.update(dataset="footprint", exchange="bitget", symbol=symbol, timeframe="1m",
                            category="03", completeness=_completeness(prints), gap_note=None if prints else "本小时没有足迹增量")
            artifacts.extend(files)
            if flow:
                kv_set(conn, f"cursor:orderflow:{symbol}", flow[-1]["bucket_ts"])

            last_oi = _cursor(conn, f"cursor:oi:{symbol}")
            oi = rows_from_query(
                conn,
                "SELECT ts, size FROM open_interest WHERE exchange='bitget' AND symbol=? AND ts>? ORDER BY ts",
                (symbol, last_oi),
            )
            files = write_table(oi, "open_interest", "bitget", symbol, "snapshot", "04", ("parquet", "csv"))
            for item in files:
                item.update(dataset="open_interest", exchange="bitget", symbol=symbol, timeframe="snapshot",
                            category="04", completeness=_completeness(oi), gap_note=None if oi else "本小时没有新的持仓量")
            artifacts.extend(files)
            if oi:
                kv_set(conn, f"cursor:oi:{symbol}", oi[-1]["ts"])

            last_fr = _cursor(conn, f"cursor:funding:{symbol}")
            funding = rows_from_query(
                conn,
                "SELECT ts, rate, kind FROM funding WHERE exchange='bitget' AND symbol=? AND ts>? ORDER BY ts",
                (symbol, last_fr),
            )
            files = write_table(funding, "funding", "bitget", symbol, "8h", "04", ("parquet", "csv", "json"))
            for item in files:
                item.update(dataset="funding", exchange="bitget", symbol=symbol, timeframe="8h",
                            category="04", completeness=_completeness(funding), gap_note=None if funding else "本小时没有新的资金费率")
            artifacts.extend(files)
            if funding:
                kv_set(conn, f"cursor:funding:{symbol}", funding[-1]["ts"])

            last_liq = _cursor(conn, f"cursor:liq:{symbol}")
            okx_symbol = {"BTCUSDT": "BTC-USDT-SWAP", "ETHUSDT": "ETH-USDT-SWAP",
                          "SOLUSDT": "SOL-USDT-SWAP", "BNBUSDT": "BNB-USDT-SWAP"}[symbol]
            liq = rows_from_query(
                conn,
                """SELECT ts, side, pos_side, price, size FROM liquidations
                   WHERE exchange='okx' AND symbol=? AND ts>? ORDER BY ts""",
                (okx_symbol, last_liq),
            )
            files = write_table(liq, "liquidations", "okx", okx_symbol, "event", "05", ("parquet", "csv"))
            gap = None if liq else "OKX 公开强平本小时没有新行。Bitget 公开 REST 不提供强平历史，没有用虚构数据填补。"
            for item in files:
                item.update(dataset="liquidations", exchange="okx", symbol=okx_symbol, timeframe="event",
                            category="05", completeness=_completeness(liq), gap_note=gap)
            artifacts.extend(files)
            if liq:
                kv_set(conn, f"cursor:liq:{symbol}", liq[-1]["ts"])

            liq_state = rows_from_query(
                conn,
                "SELECT ts, bid, ask, spread, bid_depth, ask_depth FROM liquidity WHERE exchange='bitget' AND symbol=? ORDER BY ts DESC LIMIT 30",
                (symbol,),
            )
            files = write_table(liq_state, "liquidity", "bitget", symbol, "snapshot", "05", ("csv", "json"))
            for item in files:
                item.update(dataset="liquidity", exchange="bitget", symbol=symbol, timeframe="snapshot",
                            category="05", completeness=_completeness(liq_state),
                            gap_note=None if liq_state else "没有流动性快照")
            artifacts.extend(files)

        index_payload = {
            "generated_at": utc_now(),
            "coverage": coverage(conn),
            "sources": sources(conn),
            "note": "实时分析读取本地 SQLite，不依赖 Google Drive。缺口如实记录。",
        }
        artifacts.append({**write_json(index_payload, f"data_index_{_dayhour()}.json", "10"),
                          "dataset": "index", "exchange": "multi", "symbol": "*", "timeframe": "index",
                          "category": "10", "completeness": completeness_rate(conn), "gap_note": None})
        artifacts.append({**write_markdown(_hourly_quality(conn), f"hourly_quality_{_dayhour()}.md", "10"),
                          "dataset": "quality", "exchange": "multi", "symbol": "*", "timeframe": "1h",
                          "category": "10", "completeness": completeness_rate(conn), "gap_note": None})
    return [item for item in artifacts if item.get("row_count")]


def build_daily_files() -> list[dict]:
    artifacts = []
    day = datetime.now(timezone.utc).strftime("%Y%m%d")
    settings = load_settings()
    strategy = {
        "archived_at": utc_now(),
        "applied_preset": settings.get("applied_preset"),
        "modules": settings.get("modules"),
        "extra": settings.get("extra"),
        "presets": presets_public(),
        "note": "这是当前工作副本和预设目录的快照，不是最优参数，也不含任何密钥。",
    }
    artifacts.append({**write_json(strategy, f"strategy_version_{day}.json", "06"),
                      "dataset": "strategy", "exchange": "signal-lab", "symbol": "*", "timeframe": "1d",
                      "category": "06", "completeness": 1.0, "gap_note": None})

    signals = {"archived_at": utc_now(), "symbols": {}, "errors": []}
    for symbol in CORE_SYMBOLS:
        try:
            from workbench.research import radar
            payload = radar(symbol)
            signals["symbols"][symbol] = {
                "conclusion": payload.get("conclusion"),
                "grade": payload.get("grade"),
                "preset": payload.get("preset"),
                "product_label": payload.get("product_label"),
                "history": payload.get("history"),
            }
        except Exception as exc:
            signals["errors"].append(f"{symbol}: {exc}")
            signals["symbols"][symbol] = {"conclusion": None, "reason": str(exc)}
    artifacts.append({**write_json(signals, f"signals_{day}.json", "06"),
                      "dataset": "signals", "exchange": "bitget", "symbol": "*", "timeframe": "1d",
                      "category": "06", "completeness": 1.0 if not signals["errors"] else 0.5,
                      "gap_note": "; ".join(signals["errors"]) or None})
    artifacts.append({**write_markdown(_signals_md(signals), f"signals_{day}.md", "06"),
                      "dataset": "signals", "exchange": "bitget", "symbol": "*", "timeframe": "1d",
                      "category": "06", "completeness": 1.0, "gap_note": None})

    paper = _paper_stats()
    artifacts.append({**write_json(paper, f"paper_stats_{day}.json", "07"),
                      "dataset": "paper", "exchange": "signal-lab", "symbol": paper.get("symbol") or "*",
                      "timeframe": "1d", "category": "07", "completeness": 1.0 if paper.get("available") else 0.0,
                      "gap_note": paper.get("note")})
    backtests = {"archived_at": utc_now(), "jobs": [], "errors": []}
    for symbol in ("BTCUSDT", "ETHUSDT"):
        try:
            from workbench.research import run_backtest
            backtests["jobs"].append(run_backtest(symbol))
        except Exception as exc:
            backtests["errors"].append(f"{symbol}: {exc}")
    artifacts.append({**write_json(backtests, f"backtest_{day}.json", "07"),
                      "dataset": "backtest", "exchange": "bitget", "symbol": "*", "timeframe": "1d",
                      "category": "07", "completeness": 1.0 if backtests["jobs"] else 0.0,
                      "gap_note": "; ".join(backtests["errors"]) or None})
    artifacts.append({**write_markdown(_backtest_md(backtests, paper), f"backtest_{day}.md", "07"),
                      "dataset": "backtest", "exchange": "bitget", "symbol": "*", "timeframe": "1d",
                      "category": "07", "completeness": 1.0, "gap_note": None})

    report = _research_report(signals, paper, backtests)
    artifacts.append({**write_markdown(report, f"research_report_{day}.md", "08"),
                      "dataset": "research", "exchange": "bitget", "symbol": "*", "timeframe": "1d",
                      "category": "08", "completeness": 1.0, "gap_note": None})

    docs = _interface_doc()
    artifacts.append({**write_markdown(docs, "数据中心接口说明.md", "09"),
                      "dataset": "docs", "exchange": "signal-lab", "symbol": "*", "timeframe": "doc",
                      "category": "09", "completeness": 1.0, "gap_note": None})

    with session() as conn:
        quality = _daily_quality(conn, signals, paper, backtests)
        artifacts.append({**write_markdown(quality, f"daily_quality_{day}.md", "10"),
                          "dataset": "quality", "exchange": "multi", "symbol": "*", "timeframe": "1d",
                          "category": "10", "completeness": completeness_rate(conn), "gap_note": None})
        artifacts.append({**write_json({
            "generated_at": utc_now(),
            "coverage": coverage(conn),
            "sources": sources(conn),
            "completeness": completeness_rate(conn),
        }, f"daily_index_{day}.json", "10"),
            "dataset": "index", "exchange": "multi", "symbol": "*", "timeframe": "1d",
            "category": "10", "completeness": completeness_rate(conn), "gap_note": None})
    return artifacts


def _dayhour():
    return datetime.now(timezone.utc).strftime("%Y%m%dT%H")


def _hourly_quality(conn) -> str:
    lines = ["# 小时数据质量", "", f"生成时间（UTC）：{utc_now()}", "", "## 数据来源", ""]
    for row in sources(conn):
        state = "可用" if row["ok"] else "缺口或失败"
        lines.append(f"- {row['source']}：{state}。{row['detail']}（检查于 {row['checked_at']}）")
    lines += ["", "## 覆盖", ""]
    cov = coverage(conn)
    for name, rows in cov.items():
        lines.append(f"- {name}：{len(rows)} 组序列")
        for row in rows[:12]:
            lines.append(f"  - {row['exchange']} {row['symbol']} {row['timeframe']} 行数 {row['rows']} 起 {row['start_ts']} 止 {row['end_ts']}")
    lines += ["", "实时分析只读本地库。Google Drive 只保存归档。", ""]
    return "\n".join(lines)


def _daily_quality(conn, signals, paper, backtests) -> str:
    lines = [_hourly_quality(conn), "", "# 每日数据质量", ""]
    lines.append(f"- 信号错误：{'; '.join(signals.get('errors') or ['无'])}")
    lines.append(f"- 模拟交易：{paper.get('note')}")
    lines.append(f"- 回测错误：{'; '.join(backtests.get('errors') or ['无'])}")
    lines.append("- Binance 合约：本环境接口受限，报告不把其他交易所数据标成币安。")
    lines.append("- Bitget 强平：公开 REST 不可用时只记录缺口。")
    lines.append("- OKX 强平：单独标记为 okx，不写入 Bitget 序列。")
    return "\n".join(lines)


def _signals_md(signals) -> str:
    lines = ["# 每日交易信号", "", f"生成时间（UTC）：{signals['archived_at']}", "",
             "信号来自现有工作台对 Bitget USDT 永续已收盘 K 线的评分。不是下单指令。", ""]
    for symbol, item in (signals.get("symbols") or {}).items():
        conclusion = item.get("conclusion") or {}
        lines.append(f"## {symbol}")
        lines.append(f"- 结论：{conclusion.get('action') or item.get('reason') or '无法判断'}")
        lines.append(f"- 状态：{conclusion.get('status') or '—'}")
        lines.append(f"- 分级：{item.get('grade') or '—'}")
        lines.append("")
    if signals.get("errors"):
        lines.append("## 未能计算")
        lines.extend(f"- {item}" for item in signals["errors"])
    return "\n".join(lines)


def _paper_stats() -> dict:
    import os
    from pathlib import Path

    path = os.environ.get("QSL_PAPER_DB", "").strip()
    candidates = [Path(path)] if path else []
    candidates.append(PACKAGE / "data" / "paper.sqlite3")
    for candidate in candidates:
        if candidate.is_file():
            from paper import snapshot
            state, trades, equity = snapshot(str(candidate))
            if state is None:
                continue
            return {
                "available": True,
                "symbol": state.get("symbol"),
                "equity": state.get("equity"),
                "cash": state.get("cash"),
                "trades": len(trades),
                "mode": state.get("mode"),
                "note": "统计来自本地模拟账户数据库，不是实盘成交。",
            }
    return {
        "available": False,
        "note": "当前部署没有模拟交易数据库。每日报告不编造模拟成交。回测结果另附。",
        "trades": 0,
    }


def _backtest_md(backtests, paper) -> str:
    lines = ["# 回测与模拟统计", "", f"生成时间（UTC）：{utc_now()}", "", f"模拟交易：{paper.get('note')}", ""]
    for job in backtests.get("jobs") or []:
        lines.append(f"## {job.get('symbol')}")
        lines.append(job.get("sample") or "")
        lines.append(job.get("rules") or "")
        window = job.get("window") or {}
        lines.append(f"窗口：{window.get('start')} → {window.get('end')}")
        lines.append("")
    for error in backtests.get("errors") or []:
        lines.append(f"- 回测失败：{error}")
    return "\n".join(lines)


def _research_report(signals, paper, backtests) -> str:
    lines = [
        "# Signal Lab 每日研究报告",
        "",
        f"生成时间（UTC）：{utc_now()}",
        "",
        "本报告只使用已经接通的公开合约数据。没有把模拟行情写成真实成交。",
        "",
        "## 信号摘要",
        "",
    ]
    for symbol, item in (signals.get("symbols") or {}).items():
        conclusion = item.get("conclusion") or {}
        lines.append(f"- {symbol}：{conclusion.get('action') or item.get('reason') or '无法判断'}")
    lines += ["", "## 模拟与回测", "", f"- {paper.get('note')}"]
    lines.append(f"- 完成回测品种数：{len(backtests.get('jobs') or [])}")
    lines += ["", "指标辅助判断，不预测未来，也不构成投资建议。", ""]
    return "\n".join(lines)


def _interface_doc() -> str:
    return """# Signal Lab 数据中心接口说明

实时行情分析读取本地 SQLite，不把 Google Drive 当作实时数据源。

## 公开行情

- Bitget USDT 永续 K 线、成交、订单簿、持仓量、资金费率
- OKX 公开永续强平（单独标记交易所）
- Bitget 公开强平 REST 若不可用，只在质量报告里记录缺口

## 本站接口

- `GET /api/datacenter/status` 数据中心状态
- `POST /api/datacenter/oauth/start` 开始 Google OAuth 2.0
- `GET /api/datacenter/oauth/callback` 授权回调
- `POST /api/datacenter/sync` 手动同步
- `POST /api/datacenter/auto` 自动同步开关

OAuth 令牌只保存在服务器本地密钥目录，不上传 Drive，不写入仓库。
"""
