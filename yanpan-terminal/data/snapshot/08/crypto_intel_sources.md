# 加密货币公开情报源清单（供工程接入）

- 编制日期：2026-12-21（北京时间）
- 用途：长期监控 BTC、ETH、SOL 生态、交易所、链上、巨鲸、研究型交易员、宏观监管、安全事件。
- 原则：所有链接与账号均在编制当天实际访问核对（网站看 HTTP 状态与页面标题，X 账号用 X 公开读取接口核对名称、简介、资料链接，API 实际请求）；无法核实的不写入正文，列入附录“剔除/未核实”。可信度不依据粉丝数，而依据是否一手来源、是否有编辑/审计流程、记录能否复核、是否存在利益冲突。

## 0. 内容性质标签说明

| 标签 | 含义 | 使用建议 |
|---|---|---|
| 事实 | 一手发布或链上可核验的事件/数据（官方公告、监管文件、链上转账） | 可作为触发条件，但仍需第二个来源确认重大事件 |
| 观点 | 分析、预测、解读、模型 | 只作参考，不作自动交易信号 |
| 传闻 | 未经当事方或链上证据确认的消息（早期攻击报告、媒体爆料） | 标记 pending，等待官方或链上确认 |
| 商业推广 | 上币宣传、活动、返佣链接、产品营销、生态宣传 | 降权，默认不推送 |

可信度分级：**高**＝一手官方来源；**中高**＝数据/事件可独立复核的专业机构；**中**＝可靠但有商业或主观成分；**中低/低**＝观点为主、利益冲突明显或历史表现差。

## 1. BTC/ETH/SOL 官方生态

| # | 名称 | 原始链接 | 主要价值 | 更新频率 | 可信度 | 内容性质 | 程序化接入方式 | 接入端点 |
|---|---|---|---|---|---|---|---|---|
| 1 | Bitcoin Core 官网（博客/版本发布/安全公告） | https://bitcoincore.org/en/blog/ | Bitcoin Core 版本发布说明、CVE 安全公告；协议层变更与漏洞的一手来源 | 每次发布/安全披露时更新（约每月至每季度） | 高：Bitcoin Core 项目官方站点，发布内容即软件本身的变更记录，可与 GitHub 发布交叉验证 | 事实 | RSS | https://bitcoincore.org/en/rss.xml |
| 2 | Bitcoin Core GitHub 仓库（releases） | https://github.com/bitcoin/bitcoin | 源码、发布版本、标签、安全修复提交 | 发布时更新；开发活动每日 | 高：官方代码仓库，发布由维护者签名 | 事实 | GitHub Releases Atom / GitHub REST API | https://github.com/bitcoin/bitcoin/releases.atom ; https://api.github.com/repos/bitcoin/bitcoin/releases |
| 3 | Bitcoin Core Project（X） | https://x.com/bitcoincoreorg | 版本候选、发布公告的社交渠道 | 不定期，发布时 | 高：X API 返回简介 'The Official Bitcoin Core Feed'，资料链接指向 bitcoincore.org | 事实 | X API（需开发者账号与付费额度） | X API v2: GET /2/users/by/username/bitcoincoreorg ; GET /2/users/:id/tweets |
| 4 | BIPs（Bitcoin Improvement Proposals） | https://github.com/bitcoin/bips | 比特币改进提案的状态变化（草案/通过/激活） | 不定期（提交频繁） | 高：官方提案仓库，流程公开 | 事实 + 观点（提案讨论） | GitHub Commits Atom | https://github.com/bitcoin/bips/commits.atom |
| 5 | Bitcoin Optech 周报 | https://bitcoinops.org/ | 每周汇总 Bitcoin Core、闪电网络等开发动态，附原始 PR 链接 | 每周 | 中高：第三方技术通讯，逐条链接原始 PR/邮件列表，可回溯；非官方但编辑审慎 | 事实 + 技术观点 | Atom feed | https://bitcoinops.org/feed.xml |
| 6 | Delving Bitcoin（开发者论坛） | https://delvingbitcoin.org/ | 比特币协议开发讨论、漏洞披露前讨论 | 每日多帖 | 中：开发者社区论坛，帖子为个人观点，需与官方仓库核对 | 观点 + 事实 | RSS | https://delvingbitcoin.org/latest.rss |
| 7 | Bitcoin（X，bitcoin.org 关联账号） | https://x.com/bitcoin | 比特币价格/生态宣传帖 | 每日 | 中低：X API 显示资料链接为 bitcoin.org 白皮书；bitcoin.org 为社区维护站点，非 Bitcoin Core 项目方，内容偏宣传 | 事实（价格）+ 商业推广 | X API | X API v2: /2/users/by/username/bitcoin |
| 8 | Ethereum Foundation Blog | https://blog.ethereum.org/ | 以太坊基金会公告、升级（硬分叉）计划、生态资助 | 每周至每月数篇 | 高：以太坊基金会官方博客 | 事实 + 官方观点 | RSS | https://blog.ethereum.org/feed.xml |
| 9 | Ethereum（X） | https://x.com/ethereum | 以太坊生态官方动态 | 每日 | 中高：X API 简介注明为 'maintained by' 生态账号，资料链接 ethereum.org；含生态宣传 | 事实 + 商业推广（生态宣传） | X API | X API v2: /2/users/by/username/ethereum |
| 10 | Ethereum Foundation（X） | https://x.com/ethereumfndn | 以太坊基金会官方账号 | 不定期 | 高：X API 简介 'The EF is a non-profit that supports Ethereum'，资料链接 ethereum.foundation | 事实 + 官方观点 | X API | X API v2: /2/users/by/username/ethereumfndn |
| 11 | Ethereum 客户端发布（go-ethereum / consensus-specs） | https://github.com/ethereum/go-ethereum | 执行层与共识层客户端版本、升级时间 | 发布时 | 高：官方客户端仓库 | 事实 | GitHub Releases Atom | https://github.com/ethereum/go-ethereum/releases.atom ; https://github.com/ethereum/consensus-specs/releases.atom |
| 12 | EIPs（Ethereum Improvement Proposals） | https://eips.ethereum.org/ | EIP/ERC 提案及状态 | 持续 | 高：官方提案站点 | 事实 + 观点 | Atom feed / GitHub Commits Atom | https://eips.ethereum.org/feed.xml ; https://github.com/ethereum/EIPs/commits.atom |
| 13 | Ethereum Research 论坛 | https://ethresear.ch/ | 以太坊研究者的协议研究讨论 | 每日多帖 | 中：研究社区论坛，内容为个人研究观点 | 观点 | RSS | https://ethresear.ch/latest.rss |
| 14 | Vitalik Buterin 个人网站 | https://vitalik.eth.limo/ | 以太坊联合创始人的长文（技术/治理观点） | 每月数篇 | 中高（作为观点源）：作者身份明确，但内容为个人观点，不是官方决定 | 观点 | RSS | https://vitalik.eth.limo/feed.xml |
| 15 | Solana Status（官方状态页） | https://status.solana.com/ | Solana 主网中断、性能下降、维护事件 | 事件发生时 | 高：官方状态页（Statuspage），事件记录带时间戳 | 事实 | RSS | https://status.solana.com/history.rss |
| 16 | Solana Status（X） | https://x.com/SolanaStatus | 网络状态更新的社交渠道 | 事件发生时 | 高：X API 简介 'Run by the Solana...'，带 Solana 机构关联标识 | 事实 | X API | X API v2: /2/users/by/username/SolanaStatus |
| 17 | Solana（X） | https://x.com/solana | Solana 生态公告、合作、活动 | 每日 | 中：官方生态账号，但内容大量为生态宣传与合作推广 | 事实 + 商业推广 | X API | X API v2: /2/users/by/username/solana |
| 18 | Solana Foundation | https://solana.org/ | Solana 基金会（瑞士楚格非营利）信息 | 不定期 | 高：基金会官方站点 | 事实 + 官方观点 | 仅网页，需抓取（遵守网站条款/robots） | — |
| 19 | Solana News | https://solana.com/news | Solana 生态与开发者新闻 | 每周数篇 | 中高：官方域名，但属生态媒体内容，含推广 | 事实 + 商业推广 | 仅网页，需抓取；未找到可用 RSS | — |
| 20 | Agave 验证者客户端发布（Anza） | https://github.com/anza-xyz/agave | Solana 主客户端版本发布 | 发布时 | 高：Anza 维护的主客户端仓库 | 事实 | GitHub Releases Atom | https://github.com/anza-xyz/agave/releases.atom |
| 21 | SIMD（Solana 改进文档） | https://github.com/solana-foundation/solana-improvement-documents | Solana 协议改进提案 | 持续 | 高：Solana Foundation 组织下仓库 | 事实 + 观点 | GitHub Commits Atom | https://github.com/solana-foundation/solana-improvement-documents/commits.atom |

## 2. 主流交易所公告

| # | 名称 | 原始链接 | 主要价值 | 更新频率 | 可信度 | 内容性质 | 程序化接入方式 | 接入端点 |
|---|---|---|---|---|---|---|---|---|
| 1 | Binance 公告中心（新币上线分类） | https://www.binance.com/en/support/announcement/list/48 | 上币、下架、合约上线、维护、风险提示 | 每日多条 | 高（对 Binance 自身动作）：交易所自身公告是其一手事实；但上币公告带营销属性 | 事实 + 商业推广 | 公开 JSON 接口（官网前端使用，非文档化，可能变更）+ 官方 WebSocket 公告推送 | https://www.binance.com/bapi/composite/v1/public/cms/article/list/query?type=1&catalogId=48&pageNo=1&pageSize=20 ; 文档: https://developers.binance.com/docs/cms/announcement （WebSocket 主题 com_announcement_en） |
| 2 | Binance Announcements（Telegram 公开频道） | https://t.me/s/binance_announcements | Binance 英文公告同步 | 每日 | 中高：频道标题 'Binance Announcements'，描述 'Binance Official English Group'；Telegram 频道归属无法像官网那样强验证，建议以官网公告为准 | 事实 + 商业推广 | 公开网页预览 t.me/s/<channel> 抓取（或 Telegram Bot API，需频道配置） | https://t.me/s/binance_announcements |
| 3 | Binance（X） | https://x.com/binance | 公告转发、产品与活动 | 每日多条 | 中：官方账号但营销内容占比高 | 事实 + 商业推广 | X API | X API v2: /2/users/by/username/binance |
| 4 | OKX 公告中心 | https://www.okx.com/help/section/announcements-latest-announcements | 上币、下架、维护、产品公告 | 每日多条 | 高（对 OKX 自身动作）：交易所一手公告 | 事实 + 商业推广 | 官方 REST API（公开） | https://www.okx.com/api/v5/support/announcements ; 文档: https://www.okx.com/docs-v5/en/ |
| 5 | OKX Announcements（Telegram） | https://t.me/s/OKXAnnouncements | OKX 公告同步 | 每日 | 中高：频道标题 'OKX Announcements'；以官网为准 | 事实 + 商业推广 | 公开网页预览抓取 | https://t.me/s/OKXAnnouncements |
| 6 | OKX（X） | https://x.com/okx | 公告、活动、产品 | 每日 | 中：官方但营销占比高 | 事实 + 商业推广 | X API | X API v2: /2/users/by/username/okx |
| 7 | Bitget 帮助中心 / 公告 | https://www.bitget.com/zh-CN/support | Bitget 上币、维护、下架、安全公告 | 每日多条 | 高（对 Bitget 自身动作）：交易所一手公告 | 事实 + 商业推广 | 官方 REST API（公开） | GET https://api.bitget.com/api/v3/public/annoucements?language=zh_CN ; 文档: https://www.bitget.com/legacy-docs/uta/public/Get-Announcements |
| 8 | Bitget Announcements（Telegram） | https://t.me/s/bitget_announcements | Bitget 英文公告同步 | 每日 | 中高：频道描述 'Official Bitget English Announcements Channel' | 事实 + 商业推广 | 公开网页预览抓取 | https://t.me/s/bitget_announcements |
| 9 | Bitget（X） | https://x.com/bitget | 公告、活动、产品 | 每日 | 中：官方但营销占比高 | 事实 + 商业推广 | X API | X API v2: /2/users/by/username/bitget |
| 10 | Bybit 公告中心 | https://announcements.bybit.com/en/ | 上币、维护、产品公告 | 每日 | 高（对 Bybit 自身动作）：交易所一手公告 | 事实 + 商业推广 | 官方 REST API（公开） | GET https://api.bybit.com/v5/announcements/index?locale=en-US&limit=20 ; 文档: https://bybit-exchange.github.io/docs/v5/announcement |
| 11 | Bybit Announcements（Telegram） | https://t.me/s/Bybit_Announcements | Bybit 公告同步 | 每日 | 中高：频道标题 'Bybit Announcements' | 事实 + 商业推广 | 公开网页预览抓取 | https://t.me/s/Bybit_Announcements |
| 12 | Coinbase 博客 / 状态页 | https://www.coinbase.com/blog | Coinbase 产品、上币（配合 @CoinbaseAssets）、故障与维护 | 博客每周；状态页事件时 | 高（对 Coinbase 自身动作）：上市公司（纳斯达克）官方渠道，状态页为事件记录 | 事实 + 商业推广 | 状态页 RSS；博客未找到可用 RSS（仅网页） | https://status.coinbase.com/history.rss |
| 13 | Kraken 博客 / 状态页 | https://blog.kraken.com/ | Kraken 公告、上币、故障 | 每周数篇；状态页事件时 | 高（对 Kraken 自身动作）：交易所官方渠道 | 事实 + 商业推广 | RSS | https://blog.kraken.com/rss.xml ; https://status.kraken.com/history.rss |

## 3. 链上数据分析机构

| # | 名称 | 原始链接 | 主要价值 | 更新频率 | 可信度 | 内容性质 | 程序化接入方式 | 接入端点 |
|---|---|---|---|---|---|---|---|---|
| 1 | Glassnode Research | https://research.glassnode.com/ | BTC/ETH 链上指标周报（The Week On-chain）、市场结构研究 | 每周数篇 | 中高：方法论公开、图表可复核；属商业数据公司，报告含自家产品推广；指标解读是分析观点 | 事实（数据）+ 观点 + 商业推广 | RSS | https://research.glassnode.com/rss/ |
| 2 | Glassnode API | https://docs.glassnode.com/ | 链上指标、交易所流入流出等时间序列 | 按指标频率（1h/1d 等） | 中高：数据来自链上，可与其他数据商交叉比对；需付费 API key | 事实（数据） | REST API（API key） | https://api.glassnode.com/v1/metrics/... （例：/v1/metrics/indicators/sopr?a=btc&api_key=...） |
| 3 | Glassnode（X）/ Glassnode Alerts（X） | https://x.com/glassnode | 研究摘要；@glassnodealerts 为指标与交易所流动的自动/半自动提醒 | 每周数条至每日 | 中：官方账号；alerts 账号为指标触发提醒，非人工分析 | 事实（数据）+ 观点 | X API | X API v2: /2/users/by/username/glassnode ; /2/users/by/username/glassnodealerts |
| 4 | CryptoQuant | https://cryptoquant.com/ | 交易所储备、矿工、稳定币等链上数据与研究 | 每日至每周 | 中高：数据商，方法可复核；商业公司，内容含推广 | 事实（数据）+ 观点 + 商业推广 | REST API（API key） | https://api.cryptoquant.com/v1/ ; 文档: https://cryptoquant.com/docs |
| 5 | CryptoQuant（X） | https://x.com/cryptoquant_com | 数据图表与研究摘要 | 每日 | 中：官方账号；含合作方报告推广 | 事实 + 观点 + 商业推广 | X API | X API v2: /2/users/by/username/cryptoquant_com |
| 6 | Dune | https://dune.com/ | 社区 SQL 查询与仪表盘，覆盖多链 DeFi、NFT、稳定币 | 实时/按查询 | 中：数据底层可复核，但仪表盘由社区用户编写，质量不一，需看作者与 SQL | 事实（数据，取决于查询作者） | REST API（API key） | 文档: https://dune.com/docs/api-reference/overview/introduction |
| 7 | DefiLlama | https://defillama.com/ | DeFi TVL、稳定币供应、手续费/收入、DEX 交易量；开源适配器 | 实时至每日 | 中高：适配器开源（GitHub），数据可复核；免费 API | 事实（数据） | 免费 REST API | https://api.llama.fi/protocols ; https://stablecoins.llama.fi/stablecoins ; https://api.llama.fi/overview/fees ; 文档: https://defillama.com/docs/api |
| 8 | Coin Metrics（Community Data） | https://www.talos.com/our-solutions/data/community-resources | 网络基础指标（活跃地址、交易数等）、参考汇率 | 每日 | 中高：方法论文档公开；社区 API 免费。注：coinmetrics.io 现跳转至 Talos 页面 | 事实（数据） | REST API（社区版免 key） | https://community-api.coinmetrics.io/v4/ ; 文档: https://docs.coinmetrics.io/ |
| 9 | mempool.space（比特币浏览器） | https://mempool.space/ | 比特币内存池、手续费、区块、地址交易；开源 | 实时 | 中高：直接读取比特币节点数据，代码开源，可自建节点复核 | 事实 | 免费 REST API | https://mempool.space/api/ ; 文档: https://mempool.space/docs/api/rest |
| 10 | Santiment | https://app.santiment.net/ | 链上、社交、开发活跃度数据 | 每日 | 中：商业数据商；社交指标口径需了解 | 事实（数据）+ 观点 | GraphQL API（API key） | https://app.santiment.net/insights/feed （研究文章） |

## 4. 巨鲸资金监控

| # | 名称 | 原始链接 | 主要价值 | 更新频率 | 可信度 | 内容性质 | 程序化接入方式 | 接入端点 |
|---|---|---|---|---|---|---|---|---|
| 1 | Whale Alert | https://whale-alert.io/ | 大额链上转账实时播报（含交易所地址标注） | 实时，每日多条 | 中高（交易事实）/ 低（意图解读）：转账本身来自链上可核验；'未知钱包'标注与意图推断不代表买卖；商业公司 | 事实（转账）+ 自动机器人播报 | REST API + WebSocket（API key） | wss://leviathan.whale-alert.io/ws?api_key=... ; 文档: https://developer.whale-alert.io/api-account/documentation |
| 2 | Whale Alert（X）/ Telegram | https://x.com/whale_alert | 大额转账播报 | 实时 | 中高（交易事实）：自动播报，交易所标签可能滞后或错误 | 事实 + 自动机器人播报 | X API / Telegram 公开预览 | https://t.me/s/whale_alert_io |
| 3 | Arkham | https://arkm.com/ | 地址实体标签、机构/基金/交易所钱包归属、资金流向 | 实时 | 中：实体标签为 Arkham 自行推断，可能出错；标签若来自用户竞猜需谨慎；商业平台 | 事实（链上交易）+ 观点（实体归属推断） | API（商业，需申请） | https://arkm.com/api |
| 4 | Arkham（X） | https://x.com/arkham | 实体资金动向分析、产品发布 | 每周数条 | 中：X API 显示 url=arkm.com，business 标识。注意：@ArkhamIntel 是 2010 年注册的无关个人账号，勿接入 | 事实 + 观点 + 商业推广 | X API | X API v2: /2/users/by/username/arkham |
| 5 | Lookonchain | https://lookonchain.com/ | 巨鲸、聪明钱、机构地址动向追踪与解读 | 每日多条 | 中：链上交易可核验；地址归属与'聪明钱'判断为主观分析；团队背景不完全透明 | 事实（交易）+ 观点 | X API / Telegram 公开预览；官网仅网页抓取 | https://x.com/lookonchain ; https://t.me/s/lookonchainchannel |
| 6 | 余烬 EmberCN（X） | https://x.com/EmberCN | 中文链上巨鲸动向追踪 | 每日多条 | 中低：链上事实可核验；简介自称 '非客观分析'，并含 OKX 返现注册推广链接（利益相关） | 事实 + 观点 + 商业推广 | X API | X API v2: /2/users/by/username/EmberCN |
| 7 | Ai 姨（X） | https://x.com/ai_9684xtpa | 中文链上地址、巨鲸与聪明钱追踪 | 每日 | 中低：链上事实可核验；身份匿名，分析带叙事色彩 | 事实 + 观点 | X API | X API v2: /2/users/by/username/ai_9684xtpa |
| 8 | Bubblemaps | https://x.com/bubblemaps | 持仓分布与地址关联可视化，用于识别集中持仓/内部关联 | 不定期 | 中：可视化基于链上数据可复核；有自家代币 $BMT（利益相关） | 事实（数据）+ 观点 + 商业推广 | X API；网页 | https://bubblemaps.io/ |

## 5. 有可验证研究记录的交易员/分析师

| # | 名称 | 原始链接 | 主要价值 | 更新频率 | 可信度 | 内容性质 | 程序化接入方式 | 接入端点 |
|---|---|---|---|---|---|---|---|---|
| 1 | Checkonchain（James Check） | https://newsletter.checkonchain.com/ | 比特币链上分析：成本基础、MVRV、持有者行为等，图表可复核 | 每周数篇 | 中（观点）：长期公开发表带日期的链上分析，事后可对照行情检验；提供咨询服务（利益相关）；没有经审计的交易业绩，也没有公开交易地址 | 观点 + 事实（数据）+ 商业推广（订阅/咨询） | RSS | https://newsletter.checkonchain.com/feed |
| 2 | Arthur Hayes - Crypto Trader Digest | https://cryptohayes.substack.com/ | 宏观流动性与加密市场观点文章 | 每周约一篇 | 中低（观点）：文章有日期、可事后检验；但作者是 Maelstrom 基金 CIO、Flop Labs CEO，持仓利益相关明显；无审计业绩 | 观点 + 利益相关 | RSS | https://cryptohayes.substack.com/feed |
| 3 | Willy Woo（X） | https://x.com/willywoo | 比特币链上数据与市场结构研究 | 不定期 | 中低（观点）：2016 年起公开发表链上研究，可回溯；博客 Woobull 最近文章为 2021-08-10，已停更；X 时间线接口本次未返回帖子；无审计业绩 | 观点 | X API | X API v2: /2/users/by/username/willywoo |
| 4 | PlanB（Stock-to-Flow） | https://planbtc.com/ | 比特币 S2F 模型及其历史预测 | 很少更新 | 低（作为预测源）：模型公开发表、可事后检验；历史上多次偏离实际价格，仅适合作为'可证伪模型'的反面/参照样本；不作为交易信号 | 观点（模型） | 仅网页 | — |
| 5 | 说明：未发现满足严格标准的'可验证交易业绩'个人交易员 | — | 公开、可独立审计的个人实盘业绩或公开交易地址的交易员极少；交易所跟单排行榜数据由平台自报、可筛选展示期，不足以作为可验证记录 | — | — | — | — | — |

> 严格结论：没有找到公开、可独立审计实盘业绩或公开交易地址的个人交易员。交易所跟单排行榜由平台自行统计，可挑选展示区间，不能当作可验证记录。因此本类只收录研究记录长期公开、带日期、事后可以对照检验的分析师，并把他们标为“观点源”。他们的内容不应直接进入交易决策。

## 6. 宏观经济与监管机构

| # | 名称 | 原始链接 | 主要价值 | 更新频率 | 可信度 | 内容性质 | 程序化接入方式 | 接入端点 |
|---|---|---|---|---|---|---|---|---|
| 1 | 美联储（Federal Reserve）新闻稿 | https://www.federalreserve.gov/feeds/feeds.htm | FOMC 利率决议、声明、讲话、监管公告 | 议息会议约每 6 周；其他不定期 | 高：美国央行一手发布 | 事实 + 官方观点 | RSS | https://www.federalreserve.gov/feeds/press_all.xml ; https://www.federalreserve.gov/feeds/press_monetary.xml ; https://www.federalreserve.gov/feeds/speeches.xml |
| 2 | FOMC 会议日历 | https://www.federalreserve.gov/monetarypolicy/fomccalendars.htm | 议息会议日期，用于事件风险日历 | 每年更新 | 高：官方日历 | 事实 | 仅网页，需抓取 | — |
| 3 | 美国劳工统计局 BLS（CPI、非农） | https://www.bls.gov/feed/ | CPI、就业报告等宏观数据发布 | 每月 | 高：官方统计机构一手发布 | 事实 | RSS（官方列出）+ BLS Public Data API | RSS 目录: https://www.bls.gov/feed/ ; API: https://api.bls.gov/publicAPI/v2/timeseries/data/ |
| 4 | FRED（圣路易斯联储经济数据） | https://fred.stlouisfed.org/ | 利率、CPI、流动性、美元指数等宏观时间序列 | 按序列频率 | 高：联储系统官方数据聚合 | 事实 | REST API（免费 API key） | https://api.stlouisfed.org/fred/ ; 文档: https://fred.stlouisfed.org/docs/api/fred/ |
| 5 | 美国 SEC 新闻稿 | https://www.sec.gov/newsroom/press-releases | 加密相关执法、ETF 审批、规则制定 | 每周数条 | 高：监管机构一手发布 | 事实 | RSS（需按 SEC 要求声明 User-Agent） | https://www.sec.gov/news/pressreleases.rss ; 诉讼: https://www.sec.gov/rss/litigation/litreleases.xml |
| 6 | 美国 CFTC 新闻稿 / 执法 | https://www.cftc.gov/PressRoom/PressReleases | 加密衍生品监管、执法行动 | 每周数条 | 高：监管机构一手发布 | 事实 | RSS | https://www.cftc.gov/RSS/RSSGP/rssgp.xml （新闻稿）; https://www.cftc.gov/RSS/RSSENF/rssenf.xml （执法） |
| 7 | 美国财政部 OFAC 制裁动态 | https://ofac.treasury.gov/recent-actions | 制裁名单更新（含加密地址制裁） | 每周数次 | 高：官方制裁发布 | 事实 | RSS | https://ofac.treasury.gov/rss.xml |
| 8 | 中国人民银行 | https://www.pbc.gov.cn/ | 货币政策、虚拟货币相关公告与风险提示 | 每周多条 | 高：央行一手发布 | 事实 | 仅网页，需抓取（未发现 RSS） | — |
| 9 | 香港证监会 SFC | https://www.sfc.hk/en/News-and-announcements/ | 虚拟资产交易平台发牌、通函、警告名单 | 每周 | 高：监管机构一手发布 | 事实 | RSS | https://www.sfc.hk/en/RSS-Feeds/Press-releases ; https://www.sfc.hk/en/RSS-Feeds/Circulars |
| 10 | 香港金融管理局 HKMA | https://www.hkma.gov.hk/eng/ | 稳定币监管、数字港元 | 不定期 | 高：监管机构一手发布 | 事实 | 仅网页，需抓取（未发现 RSS） | — |
| 11 | 欧盟 ESMA（MiCA） | https://www.esma.europa.eu/ | MiCA 实施、加密服务商监管动态 | 每周 | 高：监管机构一手发布 | 事实 | RSS | https://www.esma.europa.eu/rss.xml |
| 12 | 欧洲央行 ECB 新闻稿 | https://www.ecb.europa.eu/press/html/index.en.html | 欧元区利率决议、数字欧元 | 议息约每 6 周 | 高：央行一手发布 | 事实 | RSS | https://www.ecb.europa.eu/rss/press.html |
| 13 | 新加坡金融管理局 MAS | https://www.mas.gov.sg/news | 数字支付代币服务监管 | 不定期 | 高：监管机构一手发布 | 事实 | 仅网页，需抓取（未发现 RSS） | — |

## 7. 加密货币安全事件监控

| # | 名称 | 原始链接 | 主要价值 | 更新频率 | 可信度 | 内容性质 | 程序化接入方式 | 接入端点 |
|---|---|---|---|---|---|---|---|---|
| 1 | PeckShield Alert（X） | https://x.com/PeckShieldAlert | 黑客攻击、漏洞利用的快速预警 | 每日多条 | 中高：安全公司预警账号，通常附交易哈希可核验；早期预警可能引用第三方报告、金额为估计值 | 事实（链上）+ 传闻（早期未确认报告） | X API | X API v2: /2/users/by/username/PeckShieldAlert |
| 2 | SlowMist（慢雾） | https://www.slowmist.com/ | 攻击事件分析、威胁情报、安全报告 | 每周数条 | 中高：安全公司，分析常附链上证据；也是审计服务商（与被审计项目有商业关系） | 事实 + 分析观点 + 商业推广 | Medium RSS + X API | https://slowmist.medium.com/feed ; https://x.com/SlowMist_Team |
| 3 | SlowMist Hacked（被黑事件库） | https://hacked.slowmist.io/ | 历史被黑事件汇总、损失金额统计 | 持续更新 | 中高：事件库带日期与来源；统计口径需注意 | 事实 | 仅网页，需抓取 | — |
| 4 | CertiK / CertiK Alert | https://www.certik.com/blog | 攻击预警、安全研究、审计 | 每日 | 中：安全公司；审计业务带来利益关系，且历史上其审计过的项目也发生过事故，审计不等于安全保证 | 事实 + 观点 + 商业推广 | X API；博客仅网页 | https://x.com/CertiKAlert |
| 5 | BlockSec / Phalcon | https://blocksec.com/ | 攻击交易分析、资金追踪、阻断 | 每日至每周 | 中高：分析附交易哈希可复核；商业安全公司 | 事实 + 分析观点 | X API；Phalcon Explorer 仅网页 | https://x.com/Phalcon_xyz ; https://blocksec.com/phalcon/explorer |
| 6 | Chainalysis 博客 | https://www.chainalysis.com/blog/ | 黑客、制裁、非法资金流动研究报告 | 每周数篇 | 中高：链上调查公司，报告引用较严谨；服务政府与合规客户，立场偏合规视角 | 事实 + 分析观点 + 商业推广 | RSS | https://www.chainalysis.com/blog/feed/ |
| 7 | Rekt News | https://rekt.news/ | 攻击事件复盘长文、排行榜 | 每周数篇 | 中：独立媒体，复盘详细并附链接；带评论口吻 | 事实 + 观点 | 仅网页，需抓取（未找到可用 RSS）+ X API | https://x.com/RektHQ |
| 8 | DefiLlama Hacks 数据库 | https://defillama.com/hacks | 攻击事件结构化列表（金额、分类、链、目标类型） | 持续更新 | 中高：结构化、开源生态，可与 SlowMist/Rekt 交叉核对 | 事实 | REST API | https://api.llama.fi/hacks |
| 9 | ZachXBT（X） | https://x.com/zachxbt | 诈骗、盗窃、内部挪用的链上调查 | 不定期 | 中高：调查帖附地址与交易证据，可复核；个人调查者，简介显示为 Paradigm 顾问（利益相关） | 事实（证据）+ 观点（指控） | X API | X API v2: /2/users/by/username/zachxbt |
| 10 | CISA 网络安全公告 | https://www.cisa.gov/news-events/cybersecurity-advisories | 美国政府网络安全公告（偶涉加密基础设施/供应链） | 每周数条 | 高：政府机构一手发布；非加密专门 | 事实 | RSS | https://www.cisa.gov/cybersecurity-advisories/all.xml |

## 8. 工程师接入说明

### 8.1 按接入类型的采集模式

| 接入类型 | 采集方式 | 建议轮询频率 | 去重键 | 备注 |
|---|---|---|---|---|
| RSS / Atom（官方博客、GitHub releases、监管 RSS、研究博客） | 定时 GET，带 If-None-Match / If-Modified-Since，解析 feedparser | 官方/监管 5–15 分钟；研究博客 30–60 分钟；GitHub 15 分钟 | guid，无 guid 则用规范化 URL；GitHub 用 release tag 或 commit id | SEC 要求请求头声明 User-Agent（含联系方式），否则 403；BLS 对部分客户端 403，需实测 |
| 交易所公告 REST API（OKX / Bybit / Bitget） | 定时 GET 公共接口，按发布时间倒序取最新 N 条 | 1–3 分钟 | 交易所 + 公告 ID（Bitget annId）或公告 URL | Bitget 文档限频 20 次/秒/IP；OKX/Bybit 以各自文档为准 |
| Binance 公告 | 官方 WebSocket 公告主题 com_announcement_en（文档：developers.binance.com/docs/cms/announcement）；或官网前端 JSON 接口轮询 | WS 实时；JSON 轮询 1–3 分钟 | 公告 code/id | 前端 JSON 接口未文档化，可能变更或触发风控（curl 访问公告页返回 202 校验）；需做好失败告警与降级 |
| 状态页 RSS（Solana、Coinbase、Kraken） | 定时 GET | 1–5 分钟 | incident 链接或 guid + 更新时间 | 同一事件会多次更新，按“事件 ID + 更新条目”分别入库 |
| 数据 API（DefiLlama、Coin Metrics 社区版、mempool.space、Glassnode、CryptoQuant、Dune、FRED） | 定时拉取时间序列，存入时序库 | 按指标频率：链上日频每日 1 次；mempool 1–5 分钟；宏观按发布日历 | 指标名 + 资产 + 时间戳 | Glassnode/CryptoQuant/Dune/FRED 需 API key；注意授权范围与再分发条款 |
| Telegram 公开频道 | 抓取 https://t.me/s/<channel> 网页预览，或用官方 Bot/客户端 API | 1–3 分钟 | 频道名 + 消息 ID | 网页结构可能变化；遵守 Telegram 条款 |
| X 账号 | 仅使用官方 X API v2（/2/users/by/username/:username 解析 ID，/2/users/:id/tweets 拉取，或 filtered stream） | 视额度；重点账号 2–5 分钟或流式 | post id | 需要开发者账号与付费额度；不要抓取网页绕过；遵守 X 开发者协议 |
| 仅网页（PBOC、HKMA、MAS、FOMC 日历、Rekt、Solana News 等） | 定时抓取 + HTML 解析 + 内容哈希比对 | 15–60 分钟 | 规范化 URL，或 标题+日期 哈希 | 先检查 robots.txt 与网站条款；控制频率；页面改版需告警 |

### 8.2 统一数据模型（建议字段）

source_id, category, source_name, source_url, item_id, item_url, title, body, published_at, fetched_at, lang, content_type[], credibility_level, credibility_weight, entities[]（BTC/ETH/SOL/交易所/地址）, event_type（listing/delisting/maintenance/hack/regulation/macro/whale_transfer/release）, verification_state（confirmed/pending/rumor）, raw_payload

### 8.3 内容性质自动打标（初版规则，之后人工抽检修正）

- 来源默认标签取清单中的 content_type，再按关键词细化：
  - 交易所公告标题含 “list / 上线 / launch / campaign / 活动 / rewards / earn” → 加 商业推广；含 “delist / 下架 / maintenance / 维护 / suspend” → 事实。
  - 安全类早期帖含 “reported / may have been / 疑似 / unconfirmed” → 传闻，verification_state=pending；项目方或链上证据确认后改为 confirmed。
  - 巨鲸转账播报：转账本身是事实；若文本推断 “will sell / 即将抛售” → 加 观点。
  - 个人分析师、模型类来源 → 观点。
  - 含返佣/注册链接、推荐码 → 商业推广。
- 重大事件（攻击、下架、监管执法）至少两个独立来源一致，或有链上交易哈希/官方文件，才标 confirmed。

### 8.4 可信度权重建议（初始值，可调）

| 等级 | 权重 | 典型来源 |
|---|---|---|
| 高 | 1.0 | 官方生态发布、交易所自身公告、监管/央行、状态页 |
| 中高 | 0.8 | Optech、DefiLlama、Coin Metrics、mempool.space、SlowMist、Chainalysis、Whale Alert 的转账事实 |
| 中 | 0.6 | Glassnode/CryptoQuant 解读、Arkham 标签、Lookonchain、CertiK、Rekt、Dune 社区仪表盘 |
| 中低 | 0.4 | 个人分析师/交易员观点、带返佣推广的 KOL、bitcoin.org 关联宣传账号 |
| 低 | 0.2 | 历史表现差的预测模型（如 S2F）、未确认传闻 |

- 权重只表示“来源可靠程度”，不表示“可以据此交易”。观点类无论权重多少都不直接触发交易。
- 交易所公告对自己平台动作是一手事实，但对上币项目的质量不作背书。

### 8.5 认证、限频与合规

- 需要 key：Glassnode、CryptoQuant、Dune、FRED、Whale Alert API、X API（付费）。key 放密钥管理，不写入代码库。
- 免费公开：DefiLlama、Coin Metrics 社区 API、mempool.space、各 RSS、OKX/Bybit/Bitget 公告 API、GitHub Atom（GitHub REST API 未认证限 60 次/小时/IP）。
- 访问受限（本次从采集机访问出现 403/429/000，换用其他读取方式可读）：Glassnode 网站、CryptoQuant 网站、BLS、solana.com（Vercel 校验）、FRED 网站。上线前在实际服务器上复测。
- 所有抓取遵守各站 robots.txt、服务条款与 API 协议；保存原文链接与抓取时间，便于追溯。

### 8.6 机器可读文件

- crypto_intel_sources.json：数组，每个来源一个对象。
- crypto_intel_sources.csv：同样字段，UTF-8 带 BOM，便于 Excel 打开。
- 字段：category, name, url, value, update_frequency, credibility, credibility_reason, content_type, access_method, access_endpoint, verification_status, verified_date。

## 附录 A. 核实记录（2026-12-21）

| 类别 | 名称 | 链接 | 核实方式与结果 |
|---|---|---|---|
| 1. BTC/ETH/SOL 官方生态 | Bitcoin Core 官网（博客/版本发布/安全公告） | https://bitcoincore.org/en/blog/ | curl HTTP 200（RSS 为 text/xml）；RSS 条目含 'Bitcoin Core 31.3 released'、'CVE-2026-117348' |
| 1. BTC/ETH/SOL 官方生态 | Bitcoin Core GitHub 仓库（releases） | https://github.com/bitcoin/bitcoin | curl HTTP 200 application/atom+xml；最新条目 updated 2026-12-20 |
| 1. BTC/ETH/SOL 官方生态 | Bitcoin Core Project（X） | https://x.com/bitcoincoreorg | X API 用户查询：名称 'Bitcoin Core Project'，url=bitcoincore.org，最近发帖 2026-12-15（v32.2rc1） |
| 1. BTC/ETH/SOL 官方生态 | BIPs（Bitcoin Improvement Proposals） | https://github.com/bitcoin/bips | curl HTTP 200 application/atom+xml；最近提交 2026-12-18 |
| 1. BTC/ETH/SOL 官方生态 | Bitcoin Optech 周报 | https://bitcoinops.org/ | curl HTTP 200；feed 标题 'Bitcoin Optech'；最近更新 2026-12-19 |
| 1. BTC/ETH/SOL 官方生态 | Delving Bitcoin（开发者论坛） | https://delvingbitcoin.org/ | curl HTTP 200 application/rss+xml；最近条目 2026-11-28 |
| 1. BTC/ETH/SOL 官方生态 | Bitcoin（X，bitcoin.org 关联账号） | https://x.com/bitcoin | X API 用户查询：名称 'Bitcoin'，url=bitcoin.org/bitcoin.pdf，最近发帖 2026-12-21 |
| 1. BTC/ETH/SOL 官方生态 | Ethereum Foundation Blog | https://blog.ethereum.org/ | curl HTTP 200，跳转 /en/feed.xml；标题 'Ethereum Foundation Blog'；最近 2026-12-09 |
| 1. BTC/ETH/SOL 官方生态 | Ethereum（X） | https://x.com/ethereum | X API 用户查询：url=ethereum.org；最近发帖 2026-12-17 |
| 1. BTC/ETH/SOL 官方生态 | Ethereum Foundation（X） | https://x.com/ethereumfndn | X API 用户查询通过；ethereum.foundation 页面 HTTP 200 |
| 1. BTC/ETH/SOL 官方生态 | Ethereum 客户端发布（go-ethereum / consensus-specs） | https://github.com/ethereum/go-ethereum | 均 HTTP 200 atom；go-ethereum 最近 2026-12-03，consensus-specs 最近 2026-12-18 |
| 1. BTC/ETH/SOL 官方生态 | EIPs（Ethereum Improvement Proposals） | https://eips.ethereum.org/ | eips.ethereum.org HTTP 200；feed.xml 返回 Atom；EIPs 仓库提交 2026-12-19 |
| 1. BTC/ETH/SOL 官方生态 | Ethereum Research 论坛 | https://ethresear.ch/ | curl HTTP 200 application/rss+xml；最近 2026-12-18 |
| 1. BTC/ETH/SOL 官方生态 | Vitalik Buterin 个人网站 | https://vitalik.eth.limo/ | HTTP 200；feed.xml 返回 text/xml；最近文章 2026-12-07 |
| 1. BTC/ETH/SOL 官方生态 | Solana Status（官方状态页） | https://status.solana.com/ | curl HTTP 200 application/rss+xml；标题 'Solana Status - Incident History' |
| 1. BTC/ETH/SOL 官方生态 | Solana Status（X） | https://x.com/SolanaStatus | X API 用户查询：带 Solana 关联标识；最近发帖 2026-11-05 |
| 1. BTC/ETH/SOL 官方生态 | Solana（X） | https://x.com/solana | X API 用户查询：url=solana.com，business 标识；最近发帖 2026-12-21 |
| 1. BTC/ETH/SOL 官方生态 | Solana Foundation | https://solana.org/ | curl HTTP 200（solana.foundation 跳转 solana.org）；X @SolanaFndn 简介一致 |
| 1. BTC/ETH/SOL 官方生态 | Solana News | https://solana.com/news | curl 返回 429（Vercel 安全检查），webFetch 成功读取页面标题 'Solana News'；候选 RSS 路径同样 429，未确认 |
| 1. BTC/ETH/SOL 官方生态 | Agave 验证者客户端发布（Anza） | https://github.com/anza-xyz/agave | HTTP 200 atom；最近 2026-12-16 |
| 1. BTC/ETH/SOL 官方生态 | SIMD（Solana 改进文档） | https://github.com/solana-foundation/solana-improvement-documents | HTTP 200 atom；最近提交 2026-12-20 |
| 2. 主流交易所公告 | Binance 公告中心（新币上线分类） | https://www.binance.com/en/support/announcement/list/48 | JSON 接口 HTTP 返回 code 000000，含 2026-12-21 公告标题；公告页 curl 返回 202（机器人校验）；开发者文档 webFetch 确认 WebSocket 公告主题 |
| 2. 主流交易所公告 | Binance Announcements（Telegram 公开频道） | https://t.me/s/binance_announcements | curl HTTP 200；og:title 'Binance Announcements'；最近帖子 2026-12-18 |
| 2. 主流交易所公告 | Binance（X） | https://x.com/binance | X API 用户查询：url=binance.com，business 标识；最近 2026-12-20 |
| 2. 主流交易所公告 | OKX 公告中心 | https://www.okx.com/help/section/announcements-latest-announcements | API HTTP 返回 code 0 且含最新公告（XPTUSD 等上线）；文档页含路径 /api/v5/support/announcements |
| 2. 主流交易所公告 | OKX Announcements（Telegram） | https://t.me/s/OKXAnnouncements | curl HTTP 200；og:title 'OKX Announcements'；最近 2026-12-17 |
| 2. 主流交易所公告 | OKX（X） | https://x.com/okx | X API 用户查询：url=okx.com；最近 2026-12-21 |
| 2. 主流交易所公告 | Bitget 帮助中心 / 公告 | https://www.bitget.com/zh-CN/support | API v3 与 v2 路径均实测返回 code 00000 与公告列表；文档写明 GET /api/v3/public/annoucements，限频 20 次/秒/IP |
| 2. 主流交易所公告 | Bitget Announcements（Telegram） | https://t.me/s/bitget_announcements | curl HTTP 200；og:title 'Bitget Announcements'；最近 2026-12-21 |
| 2. 主流交易所公告 | Bitget（X） | https://x.com/bitget | X API 用户查询：url=bitget.com；最近 2026-12-21（注：@bitgetglobal 不存在） |
| 2. 主流交易所公告 | Bybit 公告中心 | https://announcements.bybit.com/en/ | API 实测 retCode 0，含 2026-12-18 公告；文档页标题 'Get Announcement' |
| 2. 主流交易所公告 | Bybit Announcements（Telegram） | https://t.me/s/Bybit_Announcements | curl HTTP 200；最近 2026-12-19 |
| 2. 主流交易所公告 | Coinbase 博客 / 状态页 | https://www.coinbase.com/blog | status.coinbase.com/history.rss HTTP 200 RSS；coinbase.com/blog HTTP 200；blog.coinbase.com/feed 跳转博客首页（非 RSS）；X @CoinbaseAssets 资料链接 coinbase.com/listings |
| 2. 主流交易所公告 | Kraken 博客 / 状态页 | https://blog.kraken.com/ | blog.kraken.com/feed 跳转 rss.xml，HTTP 200 RSS，最近 2026-12-17；状态页 RSS HTTP 200 |
| 3. 链上数据分析机构 | Glassnode Research | https://research.glassnode.com/ | webFetch 读取 RSS 成功，标题 'Glassnode Research'，最近 2026-12-19；curl 直连 403（Cloudflare），insights.glassnode.com/rss 跳转至此 |
| 3. 链上数据分析机构 | Glassnode API | https://docs.glassnode.com/ | docs.glassnode.com curl 403，webFetch 成功；文档示例含 api.glassnode.com 端点 |
| 3. 链上数据分析机构 | Glassnode（X）/ Glassnode Alerts（X） | https://x.com/glassnode | X API 用户查询：两者 url 分别指向 glassnode.com 与 studio.glassnode.com |
| 3. 链上数据分析机构 | CryptoQuant | https://cryptoquant.com/ | cryptoquant.com curl 403，webFetch 成功；文档页确认 API base https://api.cryptoquant.com/v1/ |
| 3. 链上数据分析机构 | CryptoQuant（X） | https://x.com/cryptoquant_com | X API 用户查询：url=cryptoquant.com；Medium feed 最近更新为 2022 年，已不作为接入源 |
| 3. 链上数据分析机构 | Dune | https://dune.com/ | dune.com HTTP 200；API 文档 HTTP 200 |
| 3. 链上数据分析机构 | DefiLlama | https://defillama.com/ | api.llama.fi/protocols、stablecoins、overview/fees 均 HTTP 200 JSON；GitHub DefiLlama 组织 HTTP 200 |
| 3. 链上数据分析机构 | Coin Metrics（Community Data） | https://www.talos.com/our-solutions/data/community-resources | community-api.coinmetrics.io/v4/catalog/assets?assets=btc 返回 JSON，数据截至 2026-12-20；coinmetrics.io 社区页跳转 talos.com；docs.coinmetrics.io 跳转 kb.talostrading.com（需登录） |
| 3. 链上数据分析机构 | mempool.space（比特币浏览器） | https://mempool.space/ | mempool.space HTTP 200；/api/v1/fees/recommended 返回 JSON |
| 3. 链上数据分析机构 | Santiment | https://app.santiment.net/ | insights.santiment.net 跳转 app.santiment.net/insights/feed，HTTP 200 |
| 4. 巨鲸资金监控 | Whale Alert | https://whale-alert.io/ | whale-alert.io HTTP 200；docs.whale-alert.io 跳转 developer.whale-alert.io 文档页，文档含 WebSocket 地址 |
| 4. 巨鲸资金监控 | Whale Alert（X）/ Telegram | https://x.com/whale_alert | X API 用户查询：url=whale-alert.io，最近 2026-12-20；t.me/s/whale_alert_io HTTP 200，最近 2026-12-20 |
| 4. 巨鲸资金监控 | Arkham | https://arkm.com/ | arkm.com HTTP 200（arkhamintelligence.com、intel.arkm.com 均跳转至此）；arkm.com/api HTTP 200 |
| 4. 巨鲸资金监控 | Arkham（X） | https://x.com/arkham | X API 用户查询：@arkham 简介 'The Source of Truth On-Chain'，url=arkm.com；@arkhamintel 简介仅 '@arkham'、无官网链接，判定非官方 |
| 4. 巨鲸资金监控 | Lookonchain | https://lookonchain.com/ | lookonchain.com HTTP 200（webFetch 超时）；X @lookonchain url=linktr.ee/Lookonchain，最近 2026-12-21；Telegram 频道 HTTP 200，最近 2026-12-21 |
| 4. 巨鲸资金监控 | 余烬 EmberCN（X） | https://x.com/EmberCN | X API 用户查询：简介含 OKX 返现链接；最近 2026-12-21 |
| 4. 巨鲸资金监控 | Ai 姨（X） | https://x.com/ai_9684xtpa | X API 用户查询：url=linktr.ee/aiaptx |
| 4. 巨鲸资金监控 | Bubblemaps | https://x.com/bubblemaps | X API 用户查询：url=bubblemaps.io，简介提及 $BMT |
| 5. 有可验证研究记录的交易员/分析师 | Checkonchain（James Check） | https://newsletter.checkonchain.com/ | HTTP 200；feed 标题 'Checkonchain Bitcoin Newsletter'，最近 2026-12-18；About 页说明其为链上分析通讯；X @_checkonchain 简介链接 newsletter，最近 2026-12-17 |
| 5. 有可验证研究记录的交易员/分析师 | Arthur Hayes - Crypto Trader Digest | https://cryptohayes.substack.com/ | HTTP 200，页面标题 'Crypto Trader Digest \| Arthur Hayes \| Substack'；feed 最近 2026-12-14；X @CryptoHayes 简介 'CEO of @Flop_Labs & CIO @Maelstromfund' |
| 5. 有可验证研究记录的交易员/分析师 | Willy Woo（X） | https://x.com/willywoo | X API 用户查询通过，简介提示谨防 Telegram 冒充；时间线返回 0 条（原因未明）；woobull.com HTTP 200 且 feed 可读，但已停更 |
| 5. 有可验证研究记录的交易员/分析师 | PlanB（Stock-to-Flow） | https://planbtc.com/ | planbtc.com HTTP 200，标题 'PlanB @100trillionUSD Stock-to-Flow (S2F) Model'；X @100trillionUSD 用户查询通过 |
| 5. 有可验证研究记录的交易员/分析师 | 说明：未发现满足严格标准的'可验证交易业绩'个人交易员 | — | 结论性说明，非来源 |
| 6. 宏观经济与监管机构 | 美联储（Federal Reserve）新闻稿 | https://www.federalreserve.gov/feeds/feeds.htm | feeds.htm、press_all.xml、press_monetary.xml 均 HTTP 200；X @federalreserve 为 government 标识 |
| 6. 宏观经济与监管机构 | FOMC 会议日历 | https://www.federalreserve.gov/monetarypolicy/fomccalendars.htm | HTTP 200 |
| 6. 宏观经济与监管机构 | 美国劳工统计局 BLS（CPI、非农） | https://www.bls.gov/feed/ | RSS 目录页 curl 403，webFetch 成功，页面列出 CPI、Employment Situation 等 RSS；具体 RSS 文件与 API 从本机 curl 均 403，未能直接验证内容 |
| 6. 宏观经济与监管机构 | FRED（圣路易斯联储经济数据） | https://fred.stlouisfed.org/ | 本机 curl 连接失败（HTTP 000）；webFetch 成功读取 API 文档（v1/v2） |
| 6. 宏观经济与监管机构 | 美国 SEC 新闻稿 | https://www.sec.gov/newsroom/press-releases | 带声明式 UA 时 HTTP 200 RSS；默认 UA 返回 403；X @SECGov 为 government 标识 |
| 6. 宏观经济与监管机构 | 美国 CFTC 新闻稿 / 执法 | https://www.cftc.gov/PressRoom/PressReleases | 两个 RSS 均 HTTP 200 application/rss+xml；X @CFTC 为 government 标识 |
| 6. 宏观经济与监管机构 | 美国财政部 OFAC 制裁动态 | https://ofac.treasury.gov/recent-actions | rss.xml HTTP 200；但最新条目日期为 2025-02-12，疑似停更，接入前需确认；recent-actions 页面 HTTP 200 |
| 6. 宏观经济与监管机构 | 中国人民银行 | https://www.pbc.gov.cn/ | HTTP 200；首页列出 2026 年第 31/32 号公告等；未发现 RSS 链接。X 上 @PBOC_Official 为无关个人账号，勿接入 |
| 6. 宏观经济与监管机构 | 香港证监会 SFC | https://www.sfc.hk/en/News-and-announcements/ | 两个 URL 均 HTTP 200 application/xml；Circulars 最新含针对持牌虚拟资产服务提供者的通函 |
| 6. 宏观经济与监管机构 | 香港金融管理局 HKMA | https://www.hkma.gov.hk/eng/ | HTTP 200；未发现 RSS 链接 |
| 6. 宏观经济与监管机构 | 欧盟 ESMA（MiCA） | https://www.esma.europa.eu/ | rss.xml HTTP 200 RSS；首页当前头条为提醒投资者核查加密服务商状态；X @ESMAComms 为 government 标识 |
| 6. 宏观经济与监管机构 | 欧洲央行 ECB 新闻稿 | https://www.ecb.europa.eu/press/html/index.en.html | HTTP 200 RSS |
| 6. 宏观经济与监管机构 | 新加坡金融管理局 MAS | https://www.mas.gov.sg/news | HTTP 200；X @MAS_sg 为 government 标识 |
| 7. 加密货币安全事件监控 | PeckShield Alert（X） | https://x.com/PeckShieldAlert | X API 用户查询：url=alert.peckshield.com；最近 2026-12-21（TAC Bridge 疑似被攻击）。peckshield.medium.com/feed 最近为 2021 年，已停更 |
| 7. 加密货币安全事件监控 | SlowMist（慢雾） | https://www.slowmist.com/ | slowmist.medium.com/feed HTTP 200，标题 'Stories by SlowMist on Medium'，最近 2026-12-15；X @SlowMist_Team url=slowmist.com |
| 7. 加密货币安全事件监控 | SlowMist Hacked（被黑事件库） | https://hacked.slowmist.io/ | HTTP 200；页面显示累计 2450 起事件，最新 2026-12-20 |
| 7. 加密货币安全事件监控 | CertiK / CertiK Alert | https://www.certik.com/blog | certik.com/blog HTTP 200；X @CertiKAlert 带 CertiK 关联标识 |
| 7. 加密货币安全事件监控 | BlockSec / Phalcon | https://blocksec.com/ | blocksec.com HTTP 200；Phalcon Explorer HTTP 200；X @Phalcon_xyz 与 @BlockSecTeam url 均为 blocksec.com |
| 7. 加密货币安全事件监控 | Chainalysis 博客 | https://www.chainalysis.com/blog/ | HTTP 200 RSS（/blog/rss/ 跳转至此）；最近 2026-12-17 |
| 7. 加密货币安全事件监控 | Rekt News | https://rekt.news/ | rekt.news HTTP 200，最新文章 2026-12-18；/rss、/feed、/rss.xml 返回 500；X @RektHQ url=rekt.news |
| 7. 加密货币安全事件监控 | DefiLlama Hacks 数据库 | https://defillama.com/hacks | 页面 HTTP 200；api.llama.fi/hacks HTTP 200 JSON |
| 7. 加密货币安全事件监控 | ZachXBT（X） | https://x.com/zachxbt | X API 用户查询通过；最近 2026-12-04 |
| 7. 加密货币安全事件监控 | CISA 网络安全公告 | https://www.cisa.gov/news-events/cybersecurity-advisories | HTTP 200 RSS；最近 2026-12-18 |

## 附录 B. 剔除或未核实的项目

| 项目 | 处理 | 原因 |
|---|---|---|
| X @ArkhamIntel | 剔除 | X API 显示为 2010 年注册的无关账号（简介仅“@arkham”，无官网）；Arkham 官方账号是 @arkham |
| X @bitgetglobal | 剔除 | X API 返回用户不存在；Bitget 官方账号是 @bitget |
| X @PBOC_Official | 剔除 | X API 显示为无关个人账号，不是中国人民银行 |
| X @Phyrex_Ni | 剔除 | X API 返回用户不存在；相近的 @PhyrexNi 简介含交易所推广链接 |
| Woobull（Willy Woo 博客） | 不作接入源 | 可访问，但最近文章为 2021-08-10，已停更 |
| CryptoQuant Medium、PeckShield Medium | 不作接入源 | feed 可访问，但最近更新分别为 2022 年、2021 年，已停更 |
| BitMEX 博客 / 研究 | 剔除 | 博客页面写明 BitMEX 已于 2026-09-23 停止交易，只发清算相关通知 |
| IntoTheBlock（X） | 剔除 | X 简介显示已并入 Sentora |
| Spot On Chain（X） | 剔除 | X 简介显示已迁移到其他账号 |
| OFAC RSS | 保留但标注 | 可访问，但最新条目日期为 2025-02-12，疑似停更，接入前需确认 |
| BLS 具体 RSS 文件 | 未直接验证 | 目录页可读，但 RSS 文件从采集机返回 403；接入前在服务器上复测 |
| Solana News RSS | 未找到 | solana.com 对采集机返回 429 校验页，候选 RSS 路径同样被拦；页面本身用其他读取方式确认存在 |
| Coinbase 博客 RSS | 未找到 | 候选 feed 地址跳回博客首页或返回 403，暂按“仅网页”处理 |
| Rekt News RSS | 未找到 | 候选 /rss、/feed、/rss.xml 均返回 500，暂按网页抓取 + X 处理 |
| FRED 网站 | 部分核实 | 采集机 curl 连接失败，改用其他读取方式读到 API 文档 |
| L2BEAT | 未收录 | l2beat.com 跳转到 ethbeat.org（页面标题 “ETHBEAT (formerly L2BEAT)”），变更情况未进一步核实 |
| Coin Metrics 文档 | 部分核实 | docs.coinmetrics.io 跳转到 Talos 知识库登录页；社区 API 本身实测可用 |
