import { useEffect, useRef } from 'react';
import {
  ColorType,
  CrosshairMode,
  createChart,
  type IChartApi,
  type UTCTimestamp,
} from 'lightweight-charts';

type Bar = { time: number; open: number; high: number; low: number; close: number; volume: number };
type Point = { time: number; value: number };
type Marker = {
  time: number;
  position: 'aboveBar' | 'belowBar';
  color: string;
  shape: 'arrowUp' | 'arrowDown' | 'circle';
  text: string;
};

export default function KlineChart({
  bars,
  overlays,
  markers,
  showEma = true,
  showBb = false,
}: {
  bars: Bar[];
  overlays?: Record<string, Point[]>;
  markers?: Marker[];
  showEma?: boolean;
  showBb?: boolean;
}) {
  const ref = useRef<HTMLDivElement>(null);
  const chartRef = useRef<IChartApi | null>(null);

  useEffect(() => {
    if (!ref.current) return;
    const chart = createChart(ref.current, {
      layout: {
        background: { type: ColorType.Solid, color: '#0b1118' },
        textColor: '#8ea0b5',
        fontFamily: "'IBM Plex Mono', monospace",
        fontSize: 11,
      },
      grid: {
        vertLines: { color: 'rgba(36, 50, 68, 0.55)' },
        horzLines: { color: 'rgba(36, 50, 68, 0.55)' },
      },
      crosshair: { mode: CrosshairMode.Normal },
      rightPriceScale: { borderColor: '#1c2a3a' },
      timeScale: { borderColor: '#1c2a3a', timeVisible: true, secondsVisible: false },
      autoSize: true,
    });
    chartRef.current = chart;
    const candle = chart.addCandlestickSeries({
      upColor: '#3dd68c',
      downColor: '#f07178',
      borderVisible: false,
      wickUpColor: '#3dd68c',
      wickDownColor: '#f07178',
    });
    const volume = chart.addHistogramSeries({
      priceFormat: { type: 'volume' },
      priceScaleId: 'vol',
    });
    chart.priceScale('vol').applyOptions({ scaleMargins: { top: 0.82, bottom: 0 } });

    const toTime = (t: number) => (t > 1e12 ? Math.floor(t / 1000) : t) as UTCTimestamp;
    candle.setData(
      bars.map((b) => ({
        time: toTime(b.time),
        open: b.open,
        high: b.high,
        low: b.low,
        close: b.close,
      })),
    );
    volume.setData(
      bars.map((b) => ({
        time: toTime(b.time),
        value: b.volume,
        color: b.close >= b.open ? 'rgba(61,214,140,0.35)' : 'rgba(240,113,120,0.35)',
      })),
    );

    const addLine = (pts: Point[] | undefined, color: string, width: 1 | 2 = 1, excludeFromScale = false) => {
      if (!pts?.length) return;
      const line = chart.addLineSeries({
        color,
        lineWidth: width,
        priceLineVisible: false,
        lastValueVisible: excludeFromScale,
        // EMA200 is computed on the full sample and can sit far from recent candles.
        // Keep it on the same price scale, but do not let it stretch the axis and shrink the candles.
        autoscaleInfoProvider: excludeFromScale ? () => null : undefined,
      });
      line.setData(pts.map((p) => ({ time: toTime(p.time), value: p.value })));
    };
    if (showEma && overlays) {
      addLine(overlays.ema20, '#d4a017', 2);
      addLine(overlays.ema50, '#4cc9f0', 1);
      addLine(overlays.ema200, '#9b8cff', 1, true);
    }
    if (showBb && overlays) {
      addLine(overlays.bb_upper, 'rgba(212,160,23,0.7)');
      addLine(overlays.bb_lower, 'rgba(212,160,23,0.7)');
      addLine(overlays.bb_mid, 'rgba(142,160,181,0.7)');
    }
    if (markers?.length) {
      const uniq = new Map<string, Marker>();
      for (const m of markers) uniq.set(`${m.time}-${m.text}-${m.shape}`, m);
      candle.setMarkers(
        [...uniq.values()]
          .sort((a, b) => a.time - b.time)
          .map((m) => ({ ...m, time: toTime(m.time) })),
      );
    }
    chart.timeScale().fitContent();
    chart.timeScale().applyOptions({ barSpacing: bars.length > 100 ? 6 : 8, rightOffset: 4 });
    return () => {
      chart.remove();
      chartRef.current = null;
    };
  }, [bars, overlays, markers, showEma, showBb]);

  return <div className="chart-box" ref={ref} />;
}
