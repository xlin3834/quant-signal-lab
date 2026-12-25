import { useEffect, useMemo, useState } from 'react';
import type { EChartsOption } from 'echarts';
import { api, clsChg, fmt, fundingPct, pct, shortTime, usd } from './api';
import EChart from './components/EChart';
import KlineChart from './components/KlineChart';

const MODULES = [
  ['overview', '市场总览', '总览'],
  ['chart', 'K线图表', 'K线'],
  ['indicators', '指标衡量', '指标'],
  ['orderflow', '订单流', '订单流'],
  ['price', '裸K价格行为', '裸K'],
  ['trend', '趋势跟踪', '趋势'],
  ['structure', '市场结构', '结构'],
  ['deriv', '资金费率与持仓', '费率'],
  ['strategy', '策略回测', '策略'],
  ['sources', '数据来源', '数据'],
] as const;

type ModuleId = (typeof MODULES)[number][0];

const SYMBOLS = ['BTCUSDT', 'ETHUSDT', 'SOLUSDT', 'BNBUSDT', 'XRPUSDT', 'DOGEUSDT', 'HYPEUSDT', 'VVVUSDT'];
const EXCHANGES = ['bitget', 'okx', 'gate', 'hyperliquid'];
const TFS = ['1h', '4h', '1d'];

function Stamp({ data }: { data?: any }) {
  if (!data) return null;
  return (
    <div className="stamp">
      数据时间 {shortTime(data.last_closed_open_utc || data.live_refresh_at_utc || data.snapshot_generated_at_utc)}
      {' · '}来源 {data.last_source || data.exchange || 'snapshot/live'}
      {data.live_ok === false ? ' · 实时刷新失败，已回退历史数据' : ''}
    </div>
  );
}

export default function App() {
  const [mod, setMod] = useState<ModuleId>('overview');
  const [exchange, setExchange] = useState('bitget');
  const [symbol, setSymbol] = useState('BTCUSDT');
  const [tf, setTf] = useState('4h');
  const [strategy, setStrategy] = useState('ema_cross_20_50');
  const [meta, setMeta] = useState<any>(null);
  const [payload, setPayload] = useState<any>(null);
  const [error, setError] = useState('');
  const [loading, setLoading] = useState(false);

  useEffect(() => {
    api('/api/meta').then(setMeta).catch((e) => setError(String(e)));
  }, []);

  useEffect(() => {
    let cancelled = false;
    const load = async () => {
      setLoading(true);
      setError('');
      try {
        const q = `exchange=${exchange}&symbol=${symbol}&timeframe=${tf}`;
        let data: any;
        if (mod === 'overview') data = await api(`/api/overview?exchange=${exchange}`);
        else if (mod === 'chart') {
          const limit = window.innerWidth < 820 ? 72 : 140;
          data = await api(`/api/chart?${q}&strategy=${strategy}&limit=${limit}`);
          const markers = data.markers || [];
          const signals = markers.filter((m: any) => m.text === '多' || m.text === '空');
          const structure = markers.filter((m: any) => m.text !== '多' && m.text !== '空').slice(-4);
          data = { ...data, markers: window.innerWidth < 820 ? signals.slice(-12) : [...structure, ...signals.slice(-16)] };
        }
        else if (mod === 'indicators') data = await api(`/api/indicators?${q}`);
        else if (mod === 'orderflow') data = await api(`/api/orderflow?exchange=${exchange}&symbol=${symbol}`);
        else if (mod === 'price') data = await api(`/api/price-action?${q}`);
        else if (mod === 'trend') data = await api(`/api/trend?${q}`);
        else if (mod === 'structure') data = await api(`/api/structure?${q}`);
        else if (mod === 'deriv') data = await api(`/api/derivatives?symbol=${symbol}`);
        else if (mod === 'strategy') {
          const rank = await api(`/api/strategies?timeframe=${tf}`);
          const detail = await api(`/api/backtest?strategy=${strategy}&symbol=${symbol}&timeframe=${tf}`);
          data = { rank, detail };
        } else data = await api('/api/sources');
        if (!cancelled) setPayload(data);
      } catch (e) {
        if (!cancelled) setError(e instanceof Error ? e.message : String(e));
      } finally {
        if (!cancelled) setLoading(false);
      }
    };
    load();
    const timer = window.setInterval(load, 60000);
    return () => {
      cancelled = true;
      window.clearInterval(timer);
    };
  }, [mod, exchange, symbol, tf, strategy]);

  const liveBits = useMemo(() => {
    const st = meta?.source_status || {};
    return EXCHANGES.map((ex) => ({ ex, ok: st[ex]?.ok, err: st[ex]?.error }));
  }, [meta]);

  return (
    <div className="app">
      <aside className="side">
        <div className="brand">
          <h1>研判终端</h1>
          <p>永续合约研究展示。公开行情，不下单，不构成投资建议。</p>
        </div>
        <nav className="nav">
          {MODULES.map(([id, label]) => (
            <button key={id} className={mod === id ? 'active' : ''} onClick={() => setMod(id)}>
              {label}
            </button>
          ))}
        </nav>
      </aside>
      <div className="main">
        <header className="topbar">
          <div className="controls">
            <select value={exchange} onChange={(e) => setExchange(e.target.value)}>
              {EXCHANGES.map((x) => <option key={x}>{x}</option>)}
            </select>
            <select value={symbol} onChange={(e) => setSymbol(e.target.value)}>
              {SYMBOLS.map((x) => <option key={x}>{x}</option>)}
            </select>
            <select value={tf} onChange={(e) => setTf(e.target.value)}>
              {TFS.map((x) => <option key={x}>{x}</option>)}
            </select>
            {(mod === 'chart' || mod === 'strategy') && (
              <select value={strategy} onChange={(e) => setStrategy(e.target.value)}>
                {(meta?.modules ? payload?.rank?.catalog : null)?.map((s: any) => (
                  <option key={s.id} value={s.id}>{s.name}</option>
                )) || (
                  <>
                    <option value="ema_cross_20_50">EMA20/50 均线交叉</option>
                    <option value="macd_cross">MACD 金叉死叉</option>
                    <option value="rsi_reversion">RSI 超买超卖回归</option>
                    <option value="bollinger_reversion">布林带回归</option>
                    <option value="bollinger_breakout">布林带突破</option>
                    <option value="donchian_20">唐奇安 20 通道突破</option>
                    <option value="supertrend">Supertrend(10,3)</option>
                    <option value="adx_di">ADX + DI 趋势</option>
                    <option value="engulfing_ema">吞没形态 + EMA50 过滤</option>
                    <option value="bos_continuation">BOS 结构延续</option>
                    <option value="liquidity_sweep">流动性扫荡反转</option>
                    <option value="funding_extreme">资金费率极端反向</option>
                  </>
                )}
              </select>
            )}
          </div>
          <div className="stamp">
            快照 {shortTime(meta?.snapshot_generated_at_utc)} · 历史抓取 {shortTime(meta?.history_fetched_at_utc)} · 实时 {shortTime(meta?.live_refresh_at_utc)}
            <div>
              {liveBits.map((b) => (
                <span key={b.ex} className={`badge ${b.ok ? 'ok' : b.ok === false ? 'bad' : ''}`} style={{ marginRight: 6 }}>
                  {b.ex}{b.ok ? ' 在线' : b.ok === false ? ' 缺口' : ' 等待'}
                </span>
              ))}
            </div>
          </div>
        </header>
        <div className="content">
          {loading && <div className="muted">正在读取真实数据…</div>}
          {error && <div className="error panel">{error}</div>}
          {payload && mod === 'overview' && <Overview data={payload} onPick={setSymbol} />}
          {payload && mod === 'chart' && <ChartPage data={payload} />}
          {payload && mod === 'indicators' && <IndicatorsPage data={payload} />}
          {payload && mod === 'orderflow' && <OrderflowPage data={payload} />}
          {payload && mod === 'price' && <PricePage data={payload} />}
          {payload && mod === 'trend' && <TrendPage data={payload} />}
          {payload && mod === 'structure' && <StructurePage data={payload} />}
          {payload && mod === 'deriv' && <DerivPage data={payload} />}
          {payload && mod === 'strategy' && <StrategyPage data={payload} onPick={setStrategy} />}
          {payload && mod === 'sources' && <SourcesPage data={payload} />}
        </div>
      </div>
      <nav className="mobile-nav">
        {MODULES.map(([id, , short]) => (
          <button key={id} className={mod === id ? 'active' : ''} onClick={() => setMod(id)}>{short}</button>
        ))}
      </nav>
    </div>
  );
}

function Overview({ data, onPick }: { data: any; onPick: (s: string) => void }) {
  return (
    <div className="grid">
      <div className="grid three">
        <div className="panel"><div className="muted">上涨家数</div><div className="kpi up">{data.breadth?.up ?? '—'}</div></div>
        <div className="panel"><div className="muted">下跌家数</div><div className="kpi down">{data.breadth?.down ?? '—'}</div></div>
        <div className="panel"><div className="muted">观察标的</div><div className="kpi">{data.breadth?.total ?? '—'}</div></div>
      </div>
      <div className="grid cards">
        {(data.cards || []).map((c: any) => (
          <div className="panel" key={c.symbol} onClick={() => onPick(c.symbol)} style={{ cursor: 'pointer' }}>
            <div className="muted">{c.symbol}</div>
            <div className="kpi">{fmt(c.ticker?.last)}</div>
            <div className={clsChg(c.ticker?.change_pct)}>{pct(c.ticker?.change_pct)}</div>
            <div className="small muted">4H {c.trend_4h?.bias || '—'} · RSI {fmt(c.indicators_4h?.rsi14, 1)}</div>
            <div className="small muted">费率 {c.oi?.funding_rate ?? c.ticker?.funding_rate ?? '—'}</div>
            {c.ticker?.stale && <div className="badge bad">快照/历史回退</div>}
          </div>
        ))}
      </div>
      <div className="note">{data.note} 快照 {shortTime(data.snapshot_generated_at_utc)} · 实时刷新 {shortTime(data.live_refresh_at_utc)}</div>
    </div>
  );
}

function ema200Note(data: any): string {
  const bars = data.bars || [];
  const ema = data.overlays?.ema200 || [];
  if (!bars.length || !ema.length) return 'EMA200 当前不可用。';
  const hi = Math.max(...bars.map((b: any) => Number(b.high)));
  const lo = Math.min(...bars.map((b: any) => Number(b.low)));
  const last = ema[ema.length - 1];
  const lastBar = bars[bars.length - 1];
  const emaMs = Number(last.time) > 1e12 ? Number(last.time) : Number(last.time) * 1000;
  const barMs = Number(lastBar.time) > 1e12 ? Number(lastBar.time) : Number(lastBar.time) * 1000;
  const aligned = emaMs === barMs;
  const outside = ema.some((p: any) => Number(p.value) > hi || Number(p.value) < lo);
  const when = shortTime(new Date(emaMs).toISOString());
  const alignText = aligned ? '时间戳与最后一根已收盘K线一致' : '时间戳与最后一根K线不一致';
  if (!outside) {
    return `EMA200 最新 ${fmt(last.value)}，时间 ${when}，${alignText}。紫线与K线共用价格轴。`;
  }
  return `EMA200 最新 ${fmt(last.value)}，时间 ${when}，${alignText}。该均线按完整样本计算，可见区间内有一段落在K线最高价 ${fmt(hi)} 与最低价 ${fmt(lo)} 之外。价格轴按K线高低缩放，蜡烛保持可读；超出区间的紫线会被裁切，完整数值见右侧指标。`;
}

function ChartPage({ data }: { data: any }) {
  return (
    <div className="grid two">
      <div className="panel">
        <h2>K线 · 成交量 · 指标叠加 · 信号标记</h2>
        <Stamp data={data.stamp} />
        <KlineChart bars={data.bars || []} overlays={data.overlays} markers={data.markers} showEma showBb={false} />
        <div className="note">{data.stamp?.visible_note || '图表显示最近已收盘K线。'} 金线 EMA20，青线 EMA50，紫线 EMA200。箭头为所选策略信号，圆点为可见区间内的 BOS/CHoCH。 {ema200Note(data)}</div>
      </div>
      <div className="panel">
        <h3>最新指标</h3>
        <MetricList latest={data.latest} />
      </div>
    </div>
  );
}

function MetricList({ latest }: { latest: any }) {
  if (!latest) return <div className="muted">暂无</div>;
  const rows = [
    ['收盘', fmt(latest.close)],
    ['EMA20', fmt(latest.ema20)],
    ['EMA50', fmt(latest.ema50)],
    ['EMA200', fmt(latest.ema200)],
    ['RSI14', fmt(latest.rsi14, 2)],
    ['ATR14', fmt(latest.atr14)],
    ['ATR%', fmt(latest.atr_pct, 3)],
    ['MACD', fmt(latest.macd)],
    ['ADX', fmt(latest.adx, 2)],
    ['+DI / -DI', `${fmt(latest.plus_di, 2)} / ${fmt(latest.minus_di, 2)}`],
    ['VWAP', fmt(latest.vwap)],
    ['CCI', fmt(latest.cci, 2)],
  ];
  return (
    <div className="table-wrap">
      <table>
        <tbody>
          {rows.map(([k, v]) => (
            <tr key={k}><td className="muted">{k}</td><td>{v}</td></tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

function lineOption(title: string, pts: any[], color = '#d4a017'): EChartsOption {
  return {
    backgroundColor: 'transparent',
    title: { text: title, textStyle: { color: '#8ea0b5', fontSize: 12 } },
    grid: { left: 40, right: 12, top: 32, bottom: 24 },
    xAxis: { type: 'category', data: (pts || []).map((p) => p.time), axisLabel: { show: false }, axisLine: { lineStyle: { color: '#1d2b3a' } } },
    yAxis: { type: 'value', scale: true, splitLine: { lineStyle: { color: '#1d2b3a' } }, axisLabel: { color: '#8ea0b5' } },
    series: [{ type: 'line', data: (pts || []).map((p) => p.value), showSymbol: false, lineStyle: { color, width: 1.5 } }],
    tooltip: { trigger: 'axis' },
  };
}

function IndicatorsPage({ data }: { data: any }) {
  return (
    <div className="grid">
      <div className="panel">
        <h2>指标衡量</h2>
        <Stamp data={data.stamp} />
        <MetricList latest={data.latest} />
      </div>
      <div className="grid two">
        <div className="panel"><EChart option={lineOption('RSI(14)', data.panels?.rsi, '#4cc9f0')} /></div>
        <div className="panel"><EChart option={lineOption('MACD 柱', data.panels?.macd_hist, '#d4a017')} /></div>
        <div className="panel"><EChart option={lineOption('ATR(14)', data.panels?.atr, '#9b8cff')} /></div>
        <div className="panel"><EChart option={lineOption('ADX(14)', data.panels?.adx, '#3dd68c')} /></div>
      </div>
    </div>
  );
}

function OrderflowPage({ data }: { data: any }) {
  const s = data.summary || {};
  const imb = data.imbalance || {};
  const cvd = (s.cvd_series || []).map((p: any) => ({ time: p.time, value: p.cvd }));
  const fp = data.footprint || [];
  return (
    <div className="grid">
      <div className="grid three">
        <div className="panel"><div className="muted">主动买量</div><div className="kpi up">{fmt(s.taker_buy_vol)}</div></div>
        <div className="panel"><div className="muted">主动卖量</div><div className="kpi down">{fmt(s.taker_sell_vol)}</div></div>
        <div className="panel"><div className="muted">净 Delta</div><div className={`kpi ${clsChg(s.net_delta_vol)}`}>{fmt(s.net_delta_vol)}</div></div>
      </div>
      <div className="grid two">
        <div className="panel">
          <h2>CVD 累计主动买卖差</h2>
          <div className="small muted">成交来源 {data.trade_source} · 盘口来源 {data.book_source}</div>
          <EChart option={lineOption('CVD', cvd, '#4cc9f0')} height={260} />
        </div>
        <div className="panel">
          <h3>盘口失衡 Top10</h3>
          <div className="kpi">{fmt(imb.imbalance, 3)}</div>
          <div className="small muted">买盘名义 {fmt(imb.bid_notional_usd)} · 卖盘名义 {fmt(imb.ask_notional_usd)}</div>
          <div className="small muted">买一 {fmt(imb.best_bid)} / 卖一 {fmt(imb.best_ask)} · 价差 {fmt(imb.spread_bps, 3)} bp</div>
          <div className="table-wrap" style={{ marginTop: 10 }}>
            <table>
              <thead><tr><th>买价</th><th>买量</th><th>卖价</th><th>卖量</th></tr></thead>
              <tbody>
                {Array.from({ length: 8 }).map((_, i) => (
                  <tr key={i}>
                    <td className="up">{fmt(imb.bids?.[i]?.price)}</td>
                    <td>{fmt(imb.bids?.[i]?.size_base)}</td>
                    <td className="down">{fmt(imb.asks?.[i]?.price)}</td>
                    <td>{fmt(imb.asks?.[i]?.size_base)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      </div>
      <div className="panel">
        <h3>足迹价格档</h3>
        <EChart
          option={{
            backgroundColor: 'transparent',
            tooltip: { trigger: 'axis' },
            legend: { textStyle: { color: '#8ea0b5' } },
            xAxis: { type: 'category', data: fp.map((r: any) => fmt(Number(r.price_bucket))), axisLabel: { color: '#8ea0b5' } },
            yAxis: { type: 'value', axisLabel: { color: '#8ea0b5' }, splitLine: { lineStyle: { color: '#1d2b3a' } } },
            series: [
              { name: '主动买', type: 'bar', stack: 'v', data: fp.map((r: any) => Number(r.buy_vol)), itemStyle: { color: '#3dd68c' } },
              { name: '主动卖', type: 'bar', stack: 'v', data: fp.map((r: any) => Number(r.sell_vol)), itemStyle: { color: '#f07178' } },
            ],
          }}
        />
      </div>
      {data.gap && <div className="panel error">{data.gap}</div>}
      <div className="note">{data.note}</div>
    </div>
  );
}

function PricePage({ data }: { data: any }) {
  const counts = Object.entries(data.counts || {});
  const rows = [...counts].reverse();
  return (
    <div className="grid two">
      <div className="panel">
        <h2>裸K价格行为</h2>
        <Stamp data={data.stamp} />
        <EChart
          height={420}
          option={{
            backgroundColor: 'transparent',
            grid: { left: 8, right: 28, top: 8, bottom: 8, containLabel: true },
            xAxis: { type: 'value', axisLabel: { color: '#8ea0b5' }, splitLine: { lineStyle: { color: '#1d2b3a' } } },
            yAxis: {
              type: 'category',
              data: rows.map((c) => String(c[0])),
              axisLabel: { color: '#d7e2ee', interval: 0, fontSize: 12 },
              axisTick: { show: false },
            },
            series: [{ type: 'bar', data: rows.map((c) => Number(c[1])), itemStyle: { color: '#d4a017' }, barMaxWidth: 18 }],
          }}
        />
      </div>
      <div className="panel">
        <h3>最近形态</h3>
        <div className="table-wrap">
          <table>
            <thead><tr><th>时间</th><th>形态</th><th>方向</th><th>收盘</th></tr></thead>
            <tbody>
              {(data.recent || []).slice(0, 18).map((p: any, i: number) => (
                <tr key={i}>
                  <td>{shortTime(new Date(p.time).toISOString())}</td>
                  <td>{p.label}</td>
                  <td className={p.direction === 'bullish' ? 'up' : p.direction === 'bearish' ? 'down' : ''}>{p.direction}</td>
                  <td>{fmt(p.close)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}

function TrendPage({ data }: { data: any }) {
  const cur = data.current || {};
  return (
    <div className="grid">
      <div className="grid three">
        <div className="panel"><div className="muted">综合偏向</div><div className="kpi">{cur.bias}</div></div>
        <div className="panel"><div className="muted">均线排列</div><div className="kpi">{cur.ema_stack}</div></div>
        <div className="panel"><div className="muted">ADX 强度</div><div className="kpi">{cur.adx_strength} · {fmt(cur.adx, 1)}</div></div>
      </div>
      <div className="panel">
        <h2>多周期趋势</h2>
        <Stamp data={data.stamp} />
        <table>
          <thead><tr><th>周期</th><th>偏向</th><th>排列</th><th>回归方向</th><th>R²</th><th>Supertrend</th></tr></thead>
          <tbody>
            {Object.entries(data.multi || {}).map(([tf, v]: any) => (
              <tr key={tf}>
                <td>{tf}</td>
                <td>{v.bias || v.reason}</td>
                <td>{v.ema_stack || '—'}</td>
                <td>{v.regression_direction || '—'}</td>
                <td>{fmt(v.r2, 3)}</td>
                <td>{v.supertrend_dir || '—'}</td>
              </tr>
            ))}
          </tbody>
        </table>
        <div className="note">趋势判断只使用已收盘K线的 EMA 排列、回归斜率和 ADX，不是胜率。</div>
      </div>
    </div>
  );
}

function StructurePage({ data }: { data: any }) {
  return (
    <div className="grid">
      <div className="grid three">
        <div className="panel"><div className="muted">结构趋势</div><div className="kpi">{data.trend}</div></div>
        <div className="panel"><div className="muted">最近事件</div><div className="kpi" style={{ fontSize: 16 }}>{data.last_event?.label || '—'}</div></div>
        <div className="panel"><div className="muted">摆动点</div><div className="kpi">{(data.swings || []).length}</div></div>
      </div>
      <div className="grid two">
        <div className="panel">
          <h2>BOS / CHoCH / MSS</h2>
          <Stamp data={data.stamp} />
          <div className="table-wrap">
            <table>
              <thead><tr><th>时间</th><th>事件</th><th>方向</th><th>收盘</th><th>突破位</th></tr></thead>
              <tbody>
                {(data.events || []).slice().reverse().map((e: any, i: number) => (
                  <tr key={i}>
                    <td>{shortTime(new Date(e.time).toISOString())}</td>
                    <td>{e.label}</td>
                    <td className={e.direction === 'bullish' ? 'up' : 'down'}>{e.direction}</td>
                    <td>{fmt(e.price)}</td>
                    <td>{fmt(e.level)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
        <div className="panel">
          <h3>流动性扫荡 / FVG / 订单块</h3>
          <div className="table-wrap">
            <table>
              <thead><tr><th>类型</th><th>说明</th><th>区间</th></tr></thead>
              <tbody>
                {(data.sweeps || []).slice(-6).reverse().map((e: any, i: number) => (
                  <tr key={`s${i}`}><td>扫荡</td><td>{e.label}</td><td>{fmt(e.level)}</td></tr>
                ))}
                {(data.fvgs || []).slice(-6).reverse().map((e: any, i: number) => (
                  <tr key={`f${i}`}><td>FVG</td><td>{e.label}</td><td>{fmt(e.bottom)} – {fmt(e.top)}</td></tr>
                ))}
                {(data.order_blocks || []).slice(-6).reverse().map((e: any, i: number) => (
                  <tr key={`o${i}`}><td>订单块</td><td>{e.label}</td><td>{fmt(e.bottom)} – {fmt(e.top)}</td></tr>
                ))}
              </tbody>
            </table>
          </div>
          <div className="note">{data.method}</div>
        </div>
      </div>
    </div>
  );
}

function DerivPage({ data }: { data: any }) {
  const bitgetFunding = (data.funding?.bitget || []).map((r: any) => ({ time: r.funding_time_ms, value: Number(r.funding_rate) * 100 }));
  return (
    <div className="grid">
      <div className="panel">
        <h2>持仓量与资金费率 · {data.symbol}</h2>
        <div className="small muted">实时刷新 {shortTime(data.live_refresh_at_utc)} · 快照 {shortTime(data.snapshot_generated_at_utc)}</div>
        <div className="table-wrap desktop-only">
          <table>
            <thead><tr><th>交易所</th><th>持仓名义 USD</th><th>持仓币数量</th><th>原始口径</th><th>实时费率</th><th>快照持仓 USD</th><th>快照基差 bp</th><th>状态</th></tr></thead>
            <tbody>
              {(data.oi || []).map((r: any) => (
                <tr key={r.exchange}>
                  <td>{r.exchange}</td>
                  <td>{usd(r.comparable?.open_interest_usd)}</td>
                  <td>{r.comparable?.open_interest_base == null ? '—' : `${fmt(r.comparable.open_interest_base, 4)} ${r.comparable.base_unit || ''}`}</td>
                  <td>{r.comparable?.raw_value == null ? '—' : `${fmt(r.comparable.raw_value, 4)} ${r.comparable.raw_unit || ''}`}</td>
                  <td>{fundingPct(r.live?.funding_rate ?? r.ticker?.funding_rate)}</td>
                  <td>{usd(r.snapshot ? Number(r.snapshot.open_interest_usd) : null)}</td>
                  <td>{r.snapshot?.basis_bps ?? '—'}</td>
                  <td>{r.available ? '有数据' : '缺口'}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        <div className="oi-cards mobile-only">
          {(data.oi || []).map((r: any) => (
            <div className="strategy-card" key={r.exchange}>
              <div className="kpi" style={{ fontSize: 16 }}>{r.exchange}</div>
              <div>持仓名义 USD {usd(r.comparable?.open_interest_usd)}</div>
              <div className="small">币数量 {r.comparable?.open_interest_base == null ? '—' : `${fmt(r.comparable.open_interest_base, 4)} ${r.comparable.base_unit || ''}`}</div>
              <div className="small">原始口径 {r.comparable?.raw_value == null ? '—' : `${fmt(r.comparable.raw_value, 4)} ${r.comparable.raw_unit || ''}`}</div>
              <div className="small">实时费率 {fundingPct(r.live?.funding_rate ?? r.ticker?.funding_rate)}</div>
              <div className="small muted">快照持仓 USD {usd(r.snapshot ? Number(r.snapshot.open_interest_usd) : null)} · 基差 {r.snapshot?.basis_bps ?? '—'} bp</div>
            </div>
          ))}
        </div>
        <div className="note">{data.oi_note}</div>
        <div className="note">
          {(data.oi || []).map((r: any) => r.comparable?.method ? `${r.exchange}：${r.comparable.method}` : null).filter(Boolean).join(' ')}
        </div>
      </div>
      <div className="grid two">
        <div className="panel">
          <h3>Bitget 资金费率历史 %</h3>
          <EChart option={lineOption('funding %', bitgetFunding, '#d4a017')} />
        </div>
        <div className="panel">
          <h3>公开强平</h3>
          <div className="table-wrap desktop-only">
            <table>
              <thead><tr><th>交易所</th><th>方向</th><th>价格</th><th>名义USD</th></tr></thead>
              <tbody>
                {(data.liquidations || []).slice(0, 12).map((r: any, i: number) => (
                  <tr key={i}><td>{r.exchange}</td><td>{r.pos_side}</td><td>{fmt(Number(r.price))}</td><td>{usd(Number(r.notional_usd_est))}</td></tr>
                ))}
              </tbody>
            </table>
          </div>
          <div className="oi-cards mobile-only">
            {(data.liquidations || []).slice(0, 8).map((r: any, i: number) => (
              <div className="strategy-card" key={i}>
                <div>{r.exchange} · {r.pos_side}</div>
                <div className="small">价格 {fmt(Number(r.price))}</div>
                <div>名义 USD {usd(Number(r.notional_usd_est))}</div>
              </div>
            ))}
          </div>
          <div className="note">{data.liquidation_note}</div>
        </div>
      </div>
    </div>
  );
}

function StrategyPage({ data, onPick }: { data: any; onPick: (id: string) => void }) {
  const rank = data.rank?.strategies || [];
  const detail = data.detail || {};
  const equity = (detail.equity_curve || []).map((p: any) => ({ time: p.time, value: p.equity }));
  return (
    <div className="grid">
      <div className="panel">
        <h2>策略列表与真实回测排名 · {data.rank?.timeframe}</h2>
        <div className="note">{data.rank?.ranking_rule} 单边手续费 0.05% + 滑点 0.02%。{data.rank?.fill_rule}</div>
        <div className="table-wrap desktop-only">
          <table>
            <thead>
              <tr>
                <th>排名</th><th>策略</th><th>家族</th><th>成交笔数</th><th>胜率</th><th>中位盈亏比</th><th>中位净收益</th><th>最差回撤</th><th>区间</th>
              </tr>
            </thead>
            <tbody>
              {rank.map((r: any) => (
                <tr key={r.strategy_id} onClick={() => onPick(r.strategy_id)} style={{ cursor: 'pointer' }}>
                  <td>{r.rank}</td>
                  <td>{r.strategy_name}{r.trades === 0 ? ' · 未触发' : r.insufficient ? ' · 样本偏少' : ''}</td>
                  <td>{r.family}</td>
                  <td>{r.trades}</td>
                  <td>{r.win_rate == null ? '—' : `${r.win_rate}%`}</td>
                  <td>{r.median_profit_factor ?? '—'}</td>
                  <td className={clsChg(r.median_net_return_pct)}>{pct(r.median_net_return_pct)}</td>
                  <td className="down">{pct(r.worst_max_drawdown_pct)}</td>
                  <td className="small">{shortTime(r.start_utc)} → {shortTime(r.end_utc)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        <div className="strategy-cards">
          {rank.map((r: any) => (
            <div className="strategy-card" key={r.strategy_id} onClick={() => onPick(r.strategy_id)}>
              <div><strong>#{r.rank} {r.strategy_name}</strong></div>
              <div className="small muted">{r.family} · 成交 {r.trades}{r.trades === 0 ? ' · 未触发' : r.insufficient ? ' · 样本偏少' : ''}</div>
              <div className="small">胜率 {r.win_rate == null ? '—' : `${r.win_rate}%`} · 盈亏比 {r.median_profit_factor ?? '—'} · 净收益 <span className={clsChg(r.median_net_return_pct)}>{pct(r.median_net_return_pct)}</span></div>
              <div className="small">最差回撤 <span className="down">{pct(r.worst_max_drawdown_pct)}</span></div>
              <div className="small muted">{shortTime(r.start_utc)} → {shortTime(r.end_utc)}</div>
            </div>
          ))}
        </div>
      </div>
      <div className="grid two">
        <div className="panel">
          <h3>{detail.strategy_name} · {detail.symbol} · {detail.exchange}</h3>
          <div className="small muted">
            样本 {detail.sample_bars} 根 · 成交 {detail.trades} · 胜率 {detail.win_rate ?? '—'}% · PF {detail.profit_factor ?? '—'} · 净收益 {pct(detail.net_return_pct)} · 回撤 {pct(detail.max_drawdown_pct)}
          </div>
          <div className="small muted">来源 {detail.history_source} · {shortTime(detail.start_utc)} → {shortTime(detail.end_utc)}</div>
          <EChart option={lineOption('权益曲线（起始=1）', equity, '#3dd68c')} height={260} />
          <div className="note">{detail.note}</div>
        </div>
        <div className="panel">
          <h3>最近成交</h3>
          <div className="table-wrap">
            <table>
              <thead><tr><th>方向</th><th>收益%</th><th>原因</th></tr></thead>
              <tbody>
                {(detail.trade_list || []).slice().reverse().slice(0, 12).map((t: any, i: number) => (
                  <tr key={i}>
                    <td className={t.side === 'long' ? 'up' : 'down'}>{t.side}</td>
                    <td className={clsChg(t.return_pct)}>{pct(t.return_pct)}</td>
                    <td>{t.reason}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      </div>
    </div>
  );
}

function SourcesPage({ data }: { data: any }) {
  return (
    <div className="grid">
      <div className="panel">
        <h2>数据来源与缺口</h2>
        <div className="small muted">快照 {shortTime(data.snapshot_generated_at_utc)} · 历史抓取 {shortTime(data.history_report?.fetched_at_utc)} · 实时 {shortTime(data.live_refresh_at_utc)}</div>
        <ul>
          {(data.gaps || []).map((g: string) => <li key={g}>{g}</li>)}
        </ul>
        <div className="table-wrap">
          <table>
            <thead><tr><th>来源</th><th>状态</th><th>时间</th><th>错误</th></tr></thead>
            <tbody>
              {Object.entries(data.source_status || {}).map(([k, v]: any) => (
                <tr key={k}><td>{k}</td><td>{v.ok ? '可用' : '不可用'}</td><td>{shortTime(v.asof)}</td><td>{v.error || '—'}</td></tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
      <div className="panel">
        <h3>已核实情报源 {data.intel_source_count} 条</h3>
        <div className="table-wrap">
          <table>
            <thead><tr><th>类别</th><th>名称</th><th>可信度</th></tr></thead>
            <tbody>
              {(data.intel_sources || []).slice(0, 20).map((s: any, i: number) => (
                <tr key={i}><td>{s.category}</td><td>{s.name}</td><td>{s.credibility}</td></tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}
