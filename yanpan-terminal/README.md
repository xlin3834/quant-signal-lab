# 研判终端

独立的中文永续合约研究网站。它不依赖、也不继续开发 `signal-lab-workbench`。界面覆盖市场总览、K 线、指标衡量、订单流、裸 K 价格行为、趋势跟踪、市场结构、资金费率与持仓量、策略回测和数据来源。

研究展示专用：不下单，不读取交易所 API Key，不构成投资建议。

## 数据

- `data/snapshot/`：2026-12-25 上午从公开接口写入 Google Drive 数据中心的真实快照（Bitget / OKX / Gate.io / Hyperliquid，BTC、ETH、SOL、BNB、XRP、DOGE、HYPE、VVV）。
- `data/history/`：因快照 1h 窗口大约只有 12 天，回测另行抓取的更长公开历史。来源与区间写在 `data/history/fetch_report.json`。
- 服务启动后会刷新上述四家的公开 REST。失败的源会显示缺口，不会用模拟行情填补。

页面会标注数据时间与来源。回测只用已收盘 K 线，信号在收盘确认、下一根开盘成交，并计入单边 0.05% 手续费和 0.02% 滑点。

## 本地运行

需要 Python 3.12+ 与 Node.js 20+。

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
cd frontend && npm install && npm run build && cd ..
DATA_DIR=./data PORT=8080 .venv/bin/python -m uvicorn backend.app.main:app --host 0.0.0.0 --port 8080
```

或：

```bash
bash scripts/start.sh
```

打开 `http://127.0.0.1:8080`。健康检查：`http://127.0.0.1:8080/api/health`。

如需重新抓取加长历史：

```bash
python3 scripts/fetch_history.py
```

## 测试

```bash
ENABLE_LIVE_REFRESH=0 .venv/bin/python -m pytest -q
```

## 部署

见 [DEPLOY.md](DEPLOY.md)。推荐自有常开主机加持久磁盘，或带持久盘且不休眠的付费实例。不要把免费临时盘当作长期地址。
