# Signal Lab 加密交易数据中心接口与 Schema 规范

- **文档版本**：v1.0（2026-12-25，Asia/Shanghai UTC+8）
- **目标根目录**：Google Drive `19PDv_dGc7IOTmKIkFOgqjnG0ItDZ6DwM`（现有 10 个分类目录，严禁重复创建）
- **安全红线**：本数据中心仅存公开行情、链上、研究与回测归档数据，严禁上传 API Key、私钥、OAuth Token、Cookie 或 `.env` 凭据。

## 1. 10 个分类目录映射与文件规范
| 目录编号 | 目录名称 | 主要格式 | 核心数据内容 | 命名规范 |
|---|---|---|---|---|
| 01 | `01 原始行情与历史K线` | `.parquet`, `.csv`, `.json` | 4 所（Bitget/OKX/Gate/Hyperliquid）8 标的 1h/4h/1d 永续 K 线 | `{exchange}_futures_klines_{YYYY-MM-DD}.parquet` |
| 02 | `02 实时成交与订单簿` | `.parquet`, `.json` | L2 深度快照（Top 50 买卖盘）与最近公开逐笔成交 | `orderbook_l2_snapshots_{YYYY-MM-DD}.parquet` |
| 03 | `03 订单流与足迹数据` | `.parquet`, `.csv` | Taker 买卖量、净 Delta、CVD 序列、价格档位足迹、盘口失衡度 | `orderflow_summary_{YYYY-MM-DD}.parquet` |
| 04 | `04 合约持仓与资金费率` | `.parquet`, `.csv`, `.json` | 持仓量 OI、Mark/Index 基差、实时与历史资金费率、多空账户比 | `open_interest_and_basis_snapshot_{YYYY-MM-DD}.parquet` |
| 05 | `05 强平与流动性数据` | `.parquet`, `.csv`, `.json` | OKX/Gate 公开强平单、DefiLlama TVL/稳定币/DEX 交易量、深度流动性汇总 | `public_liquidation_orders_{YYYY-MM-DD}.parquet` |
| 06 | `06 交易信号与策略` | `.json`, `.md` | 量化趋势状态、EMA20/50、RSI14、ATR%、支撑阻力、费率拥挤度快照 | `quant_signals_snapshot_{YYYY-MM-DD}.json` |
| 07 | `07 回测与绩效统计` | `.csv`, `.json`, `.md` | 可复现基准策略交易明细与夏普/回撤/胜率/盈亏比报告 | `baseline_ema_atr_backtest_trades_{YYYY-MM-DD}.csv` |
| 08 | `08 研究报告与论文` | `.md`, `.json`, `.csv` | 79 个已核实公开情报源清单 + 链上/宏观/监管/安全日报摘要 | `crypto_macro_security_digest_{YYYY-MM-DD}.md` |
| 09 | `09 Signal Lab 源码与接口文档` | `.md` | 本 Schema 与公开接口接入文档 | `data_center_schema_and_api_spec.md` |
| 10 | `10 数据质量与运行日志` | `.json`, `.csv`, `.md` | 全量数据索引（含 SHA256 与 Drive File ID）及数据质量审计报告 | `data_index.json`, `data_quality_report_{YYYY-MM-DD}.md` |

## 2. 核心 Parquet 表结构（Column Schema）
### 2.1 `futures_klines_consolidated_*.parquet`
- `exchange` (string), `symbol` (string), `native_symbol` (string), `timeframe` (string: `1h`/`4h`/`1d`)
- `open_time_ms` (int64), `open_time_utc` (string ISO-8601)
- `open`, `high`, `low`, `close`, `volume_base`, `volume_quote` (float64)

### 2.2 `orderbook_l2_snapshots_*.parquet` & `recent_public_trades_*.parquet`
- 订单簿：`snapshot_utc`, `exchange`, `symbol`, `side` (`bid`/`ask`), `level` (int64 1..50), `price`, `size_base`, `notional_usd`
- 逐笔成交：`exchange`, `symbol`, `trade_id`, `ts_ms`, `ts_utc`, `side` (`buy`/`sell`), `price`, `size_base`, `notional_usd`

### 2.3 `open_interest_and_basis_snapshot_*.parquet` & `funding_rates_history_*.parquet`
- 持仓基差：`snapshot_utc`, `exchange`, `symbol`, `last_price`, `mark_price`, `index_price`, `basis_bps`, `open_interest_base`, `open_interest_usd`, `current_funding_rate`, `annualized_funding_pct`, `vol_24h_usd`
- 历史费率：`exchange`, `symbol`, `funding_time_ms`, `funding_time_utc`, `funding_rate`

## 3. 已验证公开接口清单（2026-12-25 实测）
- **Bitget Futures (200 OK)**：`https://api.bitget.com/api/v2/mix/market/{tickers,candles,merge-depth,fills,history-fund-rate}`
- **OKX Swap (200 OK)**：`https://www.okx.com/api/v5/{market/tickers,market/candles,market/books,market/trades,public/open-interest,public/funding-rate,public/funding-rate-history,public/liquidation-orders,rubik/stat/contracts/long-short-account-ratio}`
- **Gate.io Futures (200 OK)**：`https://api.gateio.ws/api/v4/futures/usdt/{tickers,candlesticks,order_book,trades,funding_rate,contract_stats,liq_orders}`
- **Hyperliquid Perp (200 OK)**：`POST https://api.hyperliquid.xyz/info` (`metaAndAssetCtxs`, `candleSnapshot`, `l2Book`, `recentTrades`, `fundingHistory`)
- **DefiLlama (200 OK)**：`https://api.llama.fi/{protocols,overview/dexs,hacks}`、`https://stablecoins.llama.fi/stablecoins`
- **链上与宏观安全 (200 OK)**：`mempool.space`、`community-api.coinmetrics.io` (免费指标)、`blog.ethereum.org/feed.xml`、`federalreserve.gov`、`sec.gov`、`cftc.gov`、`cisa.gov`
- **地区限制 / 不可用源（已自动降级跳过）**：Binance Futures (`fapi.binance.com` -> HTTP 451)、Bybit (`api.bybit.com` -> HTTP 403 CloudFront 地域限制)、GitHub REST API（匿名 IP 限频 403，改用 Atom 订阅源）。

## 4. 增量归档与去重策略
- 实时高频数据落本地 SQLite/DuckDB，每小时增量归档为按日期分区的 Parquet/CSV/JSON 上传至 Google Drive；
- 通过 `(exchange, symbol, timeframe, open_time_ms)` 与文件级 `sha256` 实现幂等去重；
- 上传前必须执行正则敏感凭证扫描（API Key / 私钥 / Bearer / OAuth Token），命中任一高危模式即中止上传。
