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

function styleFor(zone) {
  if (zone.kind === "order_flow") {
    return zone.direction === "bullish"
      ? { fill: "rgba(34, 211, 238, 0.16)", line: "rgba(34, 211, 238, 0.95)" }
      : { fill: "rgba(245, 158, 11, 0.16)", line: "rgba(245, 158, 11, 0.95)" };
  }
  return zone.direction === "bullish"
    ? { fill: "rgba(34, 197, 94, 0.14)", line: "rgba(34, 197, 94, 0.95)" }
    : { fill: "rgba(239, 68, 68, 0.14)", line: "rgba(239, 68, 68, 0.95)" };
}

function labelFor(zone) {
  const timeframe = TIMEFRAME_LABEL[zone.timeframe] || zone.timeframe;
  return `${timeframe} ${zone.kind === "order_flow" ? "OF" : "OB"}`;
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

class ZoneRenderer {
  constructor(source) {
    this.source = source;
  }

  draw(target) {
    const { chart, series, zones } = this.source;
    if (!chart || !series || zones.length === 0) return;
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
      for (const zone of zones) {
        const x1 = xForTime(chart, series, zone.time);
        const x2 = zone.end_time == null ? width / ratio : xForTime(chart, series, zone.end_time);
        const yHigh = series.priceToCoordinate(zone.high);
        const yLow = series.priceToCoordinate(zone.low);
        if (x1 == null || x2 == null || yHigh == null || yLow == null) continue;
        const left = Math.min(x1, x2) * ratio;
        const right = Math.max(x1, x2) * ratio;
        const top = Math.min(yHigh, yLow) * vertical;
        const bottom = Math.max(yHigh, yLow) * vertical;
        if (right < 0 || left > width || bottom < 0 || top > height) continue;
        if (right - left < 2 || bottom - top < 2) continue;
        const colors = styleFor(zone);
        ctx.fillStyle = colors.fill;
        ctx.strokeStyle = colors.line;
        ctx.lineWidth = Math.max(1, ratio);
        ctx.setLineDash(zone.mitigated ? [4 * ratio, 3 * ratio] : []);
        ctx.fillRect(left, top, right - left, bottom - top);
        ctx.strokeRect(left, top, right - left, bottom - top);
        const text = labelFor(zone);
        const fontSize = Math.max(10, Math.round(11 * ratio));
        ctx.font = `600 ${fontSize}px Segoe UI, sans-serif`;
        ctx.setLineDash([]);
        const textWidth = ctx.measureText(text).width;
        const labelX = Math.min(Math.max(left, 4 * ratio), width - textWidth - 6 * ratio);
        const centerY = (top + bottom) / 2;
        const labelY = Math.min(height - 4 * vertical, Math.max(fontSize, centerY + fontSize / 3));
        if (labelX >= left - textWidth && labelX <= right && centerY > -fontSize && centerY < height + fontSize) {
          ctx.fillStyle = colors.line;
          ctx.fillText(text, labelX + 4 * ratio, labelY);
        }
      }
      ctx.restore();
    });
  }
}

class ZonePrimitive {
  constructor() {
    this.chart = null;
    this.series = null;
    this.zones = [];
    this.requestUpdate = () => {};
    this.onRange = () => this.requestUpdate();
    this.view = {
      zOrder: () => "top",
      renderer: () => new ZoneRenderer(this),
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

  setZones(zones) {
    this.zones = zones;
    this.requestUpdate();
  }
}

export default function Zones({ apiKey, symbol, timeframe, series, onUnauthorized }) {
  const primitiveRef = useRef(null);

  useEffect(() => {
    if (!series) return undefined;
    const primitive = new ZonePrimitive();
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
          `/zones?symbol=${encodeURIComponent(symbol)}&timeframe=${encodeURIComponent(timeframe)}`,
        );
        if (cancelled) return;
        const combined = [...(payload.order_blocks || []), ...(payload.order_flow || [])];
        combined.sort((left, right) => {
          const rank = PAINT_ORDER.indexOf(left.timeframe) - PAINT_ORDER.indexOf(right.timeframe);
          if (rank !== 0) return rank;
          return left.time - right.time;
        });
        primitiveRef.current?.setZones(combined);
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
