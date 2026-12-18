import { useEffect, useRef } from "react";
import { apiRequest } from "../api";

const TIMEFRAME_LABEL = {
  "1d": "1D",
  "4h": "4H",
  "1h": "1H",
  "15m": "15m",
  "5m": "5m",
  "1m": "1m",
};

const PAINT_ORDER = ["1d", "4h", "1h", "15m", "5m", "1m"];

function timeframeOf(setup) {
  return TIMEFRAME_LABEL[setup.timeframe] || setup.timeframe;
}

function xForTime(chart, series, time) {
  const scale = chart.timeScale();
  const exact = scale.timeToCoordinate(time);
  if (exact != null) return exact;
  const bars = series.data?.() || [];
  if (bars.length < 2) return null;
  const first = bars[0].time;
  const last = bars[bars.length - 1].time;
  const xFirst = scale.timeToCoordinate(first);
  const xLast = scale.timeToCoordinate(last);
  if (xFirst == null || xLast == null || last === first) return null;
  return xFirst + ((time - first) * (xLast - xFirst)) / (last - first);
}

class SetupRenderer {
  constructor(source) {
    this.source = source;
  }

  draw(target) {
    const { chart, series, setups } = this.source;
    if (!chart || !series || setups.length === 0) return;
    target.useBitmapCoordinateSpace((scope) => {
      const ctx = scope.context;
      const ratio = scope.horizontalPixelRatio;
      const vertical = scope.verticalPixelRatio;
      const width = scope.bitmapSize.width;
      const height = scope.bitmapSize.height;
      ctx.save();
      ctx.beginPath();
      ctx.rect(0, 0, width, height);
      ctx.clip();
      for (const setup of setups) {
        this.drawSetup(ctx, chart, series, setup, ratio, vertical, width, height);
      }
      ctx.restore();
    });
  }

  drawSetup(ctx, chart, series, setup, ratio, vertical, width, height) {
    const label = timeframeOf(setup);
    const open = setup.status === "pending" || setup.status === "active";
    const start = xForTime(chart, series, setup.time);
    const origin = xForTime(chart, series, setup.ote_time || setup.time);
    const end = open || setup.end_time == null ? width / ratio : xForTime(chart, series, setup.end_time);
    const across = width / ratio;
    if (start != null && end != null) {
      this.box(ctx, series, origin ?? start, end, setup.ote_low, setup.ote_high, ratio, vertical, width, height, {
        fill: "rgba(168, 85, 247, 0.13)",
        line: "rgba(168, 85, 247, 0.85)",
        text: `${label} OTE`,
      });
      this.box(ctx, series, start, end, setup.fvg_low, setup.fvg_high, ratio, vertical, width, height, {
        fill: "rgba(56, 189, 248, 0.16)",
        line: "rgba(125, 211, 252, 0.95)",
        text: `${label} FVG`,
      });
    }
    this.level(ctx, series, 0, across, setup.swept_price, ratio, vertical, width, height, {
      color: setup.swept_side === "sell-side" ? "rgba(52, 211, 153, 0.95)" : "rgba(251, 113, 133, 0.95)",
      dash: [5 * ratio, 4 * ratio],
      text: `${label} ${setup.swept_side === "sell-side" ? "SSL" : "BSL"}`,
    });
    this.level(ctx, series, 0, across, setup.equilibrium, ratio, vertical, width, height, {
      color: "rgba(148, 163, 184, 0.9)",
      dash: [2 * ratio, 4 * ratio],
      text: `${label} EQ`,
    });
    this.level(ctx, series, 0, across, setup.target, ratio, vertical, width, height, {
      color: "rgba(34, 197, 94, 0.98)",
      dash: [],
      text: `${label} TP`,
    });
    this.level(ctx, series, 0, across, setup.entry, ratio, vertical, width, height, {
      color: "rgba(250, 204, 21, 0.98)",
      dash: [],
      text: `${label} ENTRY`,
    });
    this.level(ctx, series, 0, across, setup.stop, ratio, vertical, width, height, {
      color: "rgba(239, 68, 68, 0.98)",
      dash: [],
      text: `${label} SL`,
    });
  }

  box(ctx, series, x1, x2, low, high, ratio, vertical, width, height, style) {
    const yHigh = series.priceToCoordinate(high);
    const yLow = series.priceToCoordinate(low);
    if (x1 == null || x2 == null || yHigh == null || yLow == null) return;
    const left = Math.min(x1, x2) * ratio;
    const right = Math.max(x1, x2) * ratio;
    const top = Math.min(yHigh, yLow) * vertical;
    const bottom = Math.max(yHigh, yLow) * vertical;
    if (right < 0 || left > width || bottom < 0 || top > height) return;
    ctx.fillStyle = style.fill;
    ctx.strokeStyle = style.line;
    ctx.lineWidth = Math.max(1, ratio);
    ctx.setLineDash([]);
    ctx.fillRect(left, top, right - left, bottom - top);
    ctx.strokeRect(left, top, right - left, bottom - top);
    this.text(ctx, style.text, left, right, (top + bottom) / 2, style.line, ratio, vertical, width, height);
  }

  level(ctx, series, x1, x2, price, ratio, vertical, width, height, style) {
    const y = series.priceToCoordinate(price);
    if (x1 == null || x2 == null || y == null) return;
    const left = Math.min(x1, x2) * ratio;
    const right = Math.max(x1, x2) * ratio;
    const pixel = y * vertical;
    if (right < 0 || left > width || pixel < -20 || pixel > height + 20) return;
    ctx.strokeStyle = style.color;
    ctx.lineWidth = Math.max(1, ratio);
    ctx.setLineDash(style.dash);
    ctx.beginPath();
    ctx.moveTo(Math.max(0, left), pixel);
    ctx.lineTo(Math.min(width, right), pixel);
    ctx.stroke();
    ctx.setLineDash([]);
    this.text(ctx, style.text, left, right, pixel - 2 * vertical, style.color, ratio, vertical, width, height, "right");
  }

  text(ctx, value, left, right, y, color, ratio, vertical, width, height, align = "left") {
    const fontSize = Math.max(10, Math.round(11 * ratio));
    ctx.font = `600 ${fontSize}px Segoe UI, sans-serif`;
    const textWidth = ctx.measureText(value).width;
    const x = align === "right"
      ? Math.max(left + 4 * ratio, Math.min(right, width) - textWidth - 8 * ratio)
      : Math.min(Math.max(left, 4 * ratio), width - textWidth - 8 * ratio);
    const baseline = Math.min(height - 4 * vertical, Math.max(fontSize, y));
    if (x + textWidth < left || x > right || baseline < 0 || baseline > height) return;
    ctx.fillStyle = color;
    ctx.fillText(value, x, baseline);
  }
}

class SetupPrimitive {
  constructor() {
    this.chart = null;
    this.series = null;
    this.setups = [];
    this.chartTimeframe = "";
    this.requestUpdate = () => {};
    this.onRange = () => this.requestUpdate();
    this.view = {
      zOrder: () => "top",
      renderer: () => new SetupRenderer(this),
    };
  }

  attached(param) {
    this.chart = param.chart;
    this.series = param.series;
    this.requestUpdate = param.requestUpdate;
    param.chart.timeScale().subscribeVisibleLogicalRangeChange(this.onRange);
  }

  detached() {
    this.chart?.timeScale().unsubscribeVisibleLogicalRangeChange(this.onRange);
    this.chart = null;
    this.series = null;
  }

  paneViews() {
    return [this.view];
  }

  updateAllViews() {}

  autoscaleInfo() {
    const prices = [];
    for (const setup of this.setups) {
      if (setup.timeframe !== this.chartTimeframe) continue;
      prices.push(setup.entry, setup.stop, setup.target, setup.ote_low, setup.ote_high, setup.fvg_low, setup.fvg_high);
    }
    if (prices.length === 0) return null;
    return {
      priceRange: {
        minValue: Math.min(...prices),
        maxValue: Math.max(...prices),
      },
    };
  }

  setSetups(setups, chartTimeframe) {
    this.setups = setups;
    this.chartTimeframe = chartTimeframe;
    this.requestUpdate();
  }
}

export default function Setups({ apiKey, symbol, timeframe, series, onUnauthorized }) {
  const primitiveRef = useRef(null);

  useEffect(() => {
    if (!series) return undefined;
    const primitive = new SetupPrimitive();
    series.attachPrimitive(primitive);
    primitiveRef.current = primitive;
    return () => {
      series.detachPrimitive(primitive);
      if (primitiveRef.current === primitive) primitiveRef.current = null;
    };
  }, [series]);

  useEffect(() => {
    if (!apiKey || !symbol || !timeframe) return undefined;
    let cancelled = false;

    async function load() {
      try {
        const payload = await apiRequest(
          apiKey,
          `/setups?symbol=${encodeURIComponent(symbol)}&timeframe=${encodeURIComponent(timeframe)}`,
        );
        if (cancelled) return;
        const setups = [...(payload.setups || [])];
        setups.sort((left, right) => PAINT_ORDER.indexOf(left.timeframe) - PAINT_ORDER.indexOf(right.timeframe));
        primitiveRef.current?.setSetups(setups, timeframe);
      } catch (error) {
        if (error.status === 401) onUnauthorized?.();
      }
    }

    load();
    const timer = setInterval(load, 15000);
    return () => {
      cancelled = true;
      clearInterval(timer);
    };
  }, [apiKey, symbol, timeframe, series, onUnauthorized]);

  return null;
}
