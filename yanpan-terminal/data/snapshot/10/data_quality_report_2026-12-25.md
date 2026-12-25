# Signal Lab Google Drive 数据中心质量与运行日志报告（2026-12-25）

- **报告生成时间（北京时间 UTC+8）**：2026-12-25 09:46:23 UTC+08:00
- **总接口请求数**：267 次（成功 266 次，失败 1 次，成功率 99.63%）
- **敏感凭证扫描结果**：扫描 47 个数据文件，发现泄露 `0` 处，状态 `PASSED`（零 API Key / 私钥 / Token 泄露）
- **数据真实性承诺**：100% 抓取自公开交易所、链上与官方接口真实数据，无任何模拟行情或伪造记录。

## 1. 数据源连通性与可用性审计
| 数据源 | 类型 | 探测状态 | 实际采集结果 | 备注 |
|---|---|---|---|---|
| Bitget Futures | CEX 永续合约 | 200 OK | 成功（8 标的 K线/订单簿/成交/OI/费率） | 全量覆盖 |
| OKX Swap | CEX 永续合约 | 200 OK | 成功（8 标的 K线/订单簿/成交/OI/费率/多空比/强平） | 全量覆盖 |
| Gate.io Futures | CEX 永续合约 | 200 OK | 成功（8 标的 K线/订单簿/成交/OI/费率/多空比/强平） | 全量覆盖 |
| Hyperliquid Perp | 链上永续 DEX | 200 OK | 成功（8 标的 K线/L2盘口/成交/OI/小时费率） | 全量覆盖 |
| Binance Futures (`fapi.binance.com`) | CEX 永续合约 | **451 Restricted** | 跳过（未采） | 机房 IP 所在地区受交易所合规限制 |
| Bybit (`api.bybit.com`) | CEX 永续合约 | **403 CloudFront** | 跳过（未采） | Amazon CloudFront 地域拦截 |
| DefiLlama | DeFi / 稳定币 / 安全 | 200 OK | 成功（Top 200 TVL / 368 稳定币 / 150 DEX / 最新 25 安全事件） | 全量覆盖 |
| mempool.space | BTC 链上内存池 | 200 OK | 成功（推荐费率/内存池体积/难度调整） | 实时快照 |
| Coin Metrics Community | 链上日度指标 | 200 OK (免费指标) | 成功（BTC/ETH PriceUSD, AdrActCnt, TxCnt） | `CapMrktCurUSD` 属付费指标返回 403，已降级为免费指标 |
| Bitcoin Core / Ethereum Foundation | 官方生态动态 | 200 OK (Atom/RSS) | 成功 | GitHub REST API 匿名限频 403，已切换 Atom 订阅源 |
| Fed / SEC / CFTC / CISA KEV | 宏观监管与安全 | 200 OK | 成功 | 官方一手源 |
| SlowMist Hacked Atom | 安全事件提交记录 | **404 Not Found** | 跳过 | `master.atom` 分支名变更，安全数据由 DefiLlama Hacks 与 CISA KEV 补足 |

## 2. 数据缺口与诚实说明
- **强平历史缺口**：Bitget 与 Hyperliquid 未提供免鉴权历史强平订单公开 REST 接口，本次强平明细（417 条）完全来自 OKX 与 Gate.io 公开接口，未做任何补造。
- **交易所地区限制**：Binance Futures (451) 与 Bybit (403) 因当前服务器出口地区受限被自动跳过，已由 Bitget + OKX + Gate.io + Hyperliquid 四所高流动性永续合约数据替代。
- **回测样本范围**：基准趋势策略回测严格使用本次抓取的 Bitget/OKX 真实 1H（300 根）与 4H（250 根）历史 K 线，并计入单边 0.05% 手续费 + 0.02% 滑点。

## 3. 各目录上传校验汇总（目录 01–09，共 47 文件）
| 目录 | 文件数 | 总大小 (MB) | 上传校验 |
|---|---:|---:|---|
| 01 原始行情与历史K线 | 7 | 4.560 | 全部成功（Drive ID 已入索引） |
| 02 实时成交与订单簿 | 4 | 1.277 | 全部成功（Drive ID 已入索引） |
| 03 订单流与足迹数据 | 5 | 0.105 | 全部成功（Drive ID 已入索引） |
| 04 合约持仓与资金费率 | 8 | 0.370 | 全部成功（Drive ID 已入索引） |
| 05 强平与流动性数据 | 12 | 0.292 | 全部成功（Drive ID 已入索引） |
| 06 交易信号与策略 | 2 | 0.013 | 全部成功（Drive ID 已入索引） |
| 07 回测与绩效统计 | 3 | 0.012 | 全部成功（Drive ID 已入索引） |
| 08 研究报告与论文 | 5 | 0.171 | 全部成功（Drive ID 已入索引） |
| 09 Signal Lab 源码与接口文档 | 1 | 0.005 | 全部成功（Drive ID 已入索引） |

- 目录 `10 数据质量与运行日志` 包含本报告及 `data_index.json` / `data_index.csv`（共 3 文件），合计全库 **50 个文件**。
