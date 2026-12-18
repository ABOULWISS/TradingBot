import { useEffect, useRef, useState } from "react";
import { CandlestickSeries, createChart } from "lightweight-charts";
import { apiRequest, openPriceSocket } from "../api";
import { toSafeNumber, toUnixSeconds } from "../utils/time";

const MAX_VISIBLE_BARS = 150;
const TIMEFRAMES = [
  { label: "1m", value: "1m" },
  { label: "5m", value: "5m" },
  { label: "15m", value: "15m" },
  { label: "1H", value: "1h" },
  { label: "4H", value: "4h" },
  { label: "1D", value: "1d" },
];

function normalizeCandles(raw) {
  const byTime = new Map();
  for (const row of raw || []) {
    const time = toUnixSeconds(row.time ?? row.Timestamp);
    const open = toSafeNumber(row.open ?? row.Open);
    const high = toSafeNumber(row.high ?? row.High);
    const low = toSafeNumber(row.low ?? row.Low);
    const close = toSafeNumber(row.close ?? row.Close);
    if (!time || open == null || high == null || low == null || close == null) continue;
    byTime.set(time, {
      id: toSafeNumber(row.id ?? row.MarketDataID),
      time,
      open,
      high,
      low,
      close,
    });
  }
  return [...byTime.values()].sort((left, right) => left.time - right.time);
}

export default function CandleChart({
  apiKey,
  symbol,
  priceDigits = 2,
  timeframe,
  onTimeframeChange,
  onReady,
  onLoaded,
  onUnauthorized,
  onStatus,
}) {
  const containerRef = useRef(null);
  const chartRef = useRef(null);
  const seriesRef = useRef(null);
  const candlesRef = useRef([]);
  const [loading, setLoading] = useState(true);
  const [candleCount, setCandleCount] = useState(0);
  const [warning, setWarning] = useState("");
  const [error, setError] = useState("");

  useEffect(() => {
    const container = containerRef.current;
    if (!container) return;

    const chart = createChart(container, {
      autoSize: true,
      layout: {
        background: { color: "#0b1220" },
        textColor: "#cbd5e1",
        fontSize: 12,
      },
      grid: {
        vertLines: { color: "#132033" },
        horzLines: { color: "#132033" },
      },
      timeScale: {
        timeVisible: true,
        secondsVisible: false,
        shiftVisibleRangeOnNewBar: true,
        rightOffset: 6,
      },
      rightPriceScale: { borderColor: "#1e293b" },
      crosshair: { mode: 0 },
    });

    const series = chart.addSeries(CandlestickSeries, {
      upColor: "#22c55e",
      downColor: "#ef4444",
      wickUpColor: "#22c55e",
      wickDownColor: "#ef4444",
      borderVisible: false,
      priceFormat: { type: "price", precision: priceDigits, minMove: 10 ** -priceDigits },
    });

    chartRef.current = chart;
    seriesRef.current = series;
    onReady?.({ chart, series, candlesRef });

    const resize = () => {
      const width = container.clientWidth;
      const height = container.clientHeight;
      if (width > 0 && height > 0) chart.resize(width, height);
    };
    resize();
    const observer = new ResizeObserver(resize);
    observer.observe(container);

    return () => {
      observer.disconnect();
      chart.remove();
      chartRef.current = null;
      seriesRef.current = null;
    };
  }, [onReady, priceDigits]);

  useEffect(() => {
    seriesRef.current?.applyOptions({
      priceFormat: { type: "price", precision: priceDigits, minMove: 10 ** -priceDigits },
    });
  }, [priceDigits]);

  useEffect(() => {
    if (!seriesRef.current || !chartRef.current) return undefined;
    let cancelled = false;

    async function load() {
      setLoading(true);
      setError("");
      setWarning("");
      try {
        try {
          const params = `symbol=${encodeURIComponent(symbol)}&timeframe=${encodeURIComponent(timeframe)}`;
          await apiRequest(apiKey, `/store?${params}&limit=500`, { method: "POST" });
          await apiRequest(apiKey, `/market-structure/storepertimeframe?${params}`, { method: "POST" });
        } catch (err) {
          if (err.status === 401) throw err;
          if (!cancelled) setWarning(err.message || "Candle download did not finish.");
        }

        const raw = await apiRequest(
          apiKey,
          `/getallpertf?symbol=${encodeURIComponent(symbol)}&tf=${encodeURIComponent(timeframe)}&limit=3000`,
        );
        if (cancelled) return;

        const data = normalizeCandles(raw);
        candlesRef.current = data;
        setCandleCount(data.length);
        seriesRef.current.setData(data);
        const end = data.length;
        chartRef.current.timeScale().setVisibleLogicalRange({
          from: Math.max(0, end - MAX_VISIBLE_BARS),
          to: end + 2,
        });
        onLoaded?.();
      } catch (err) {
        if (cancelled) return;
        setError(err.message || "Could not load candles.");
        if (err.status === 401) onUnauthorized?.();
      } finally {
        if (!cancelled) setLoading(false);
      }
    }

    load();
    return () => {
      cancelled = true;
    };
  }, [apiKey, symbol, timeframe, onLoaded, onUnauthorized]);

  useEffect(() => {
    if (!seriesRef.current) return undefined;

    return openPriceSocket({
      apiKey,
      symbol,
      timeframe,
      onStatus,
      onError: (message) => setWarning(message),
      onCandle: (incoming) => {
        const candle = {
          time: toUnixSeconds(incoming.time),
          open: toSafeNumber(incoming.open),
          high: toSafeNumber(incoming.high),
          low: toSafeNumber(incoming.low),
          close: toSafeNumber(incoming.close),
        };
        if (!candle.time || candle.open == null || candle.high == null || candle.low == null || candle.close == null) {
          return;
        }
        const rows = candlesRef.current;
        const last = rows[rows.length - 1];
        if (!last || candle.time > last.time) {
          rows.push(candle);
          setCandleCount(rows.length);
        } else if (candle.time === last.time) {
          rows[rows.length - 1] = { ...last, ...candle };
        } else {
          return;
        }
        seriesRef.current?.update(candle);
      },
    });
  }, [apiKey, symbol, timeframe, onStatus]);

  return (
    <section className="chart-pane">
      <div className="chart-toolbar">
        <div className="timeframes" role="group" aria-label="Timeframe">
          {TIMEFRAMES.map((item) => (
            <button
              key={item.value}
              type="button"
              className={item.value === timeframe ? "active" : ""}
              onClick={() => onTimeframeChange(item.value)}
            >
              {item.label}
            </button>
          ))}
        </div>
        <p className="legend">
          <span className="swatch bos" /> BOS
          <span className="swatch choch" /> CHOCH
          <span className="swatch ob-buy" /> Bull OB
          <span className="swatch ob-sell" /> Bear OB
          <span className="swatch of-buy" /> Bull OF
          <span className="swatch of-sell" /> Bear OF
          <span className="swatch fvg" /> FVG
          <span className="swatch ote" /> OTE
          <span className="swatch entry" /> Entry
          <span className="swatch stop" /> SL
          <span className="swatch target" /> TP
        </p>
      </div>

      {error ? <p className="banner error" role="alert">{error}</p> : null}
      {warning ? <p className="banner warn" role="status">{warning}</p> : null}

      <div className="chart-surface" ref={containerRef} />
      {loading ? <p className="overlay">Loading candles…</p> : null}
      {!loading && !error && candleCount === 0 ? (
        <p className="overlay">No closed candles for this symbol yet.</p>
      ) : null}
    </section>
  );
}
