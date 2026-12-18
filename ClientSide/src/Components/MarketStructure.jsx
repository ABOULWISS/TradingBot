import { useEffect, useRef } from "react";
import { createSeriesMarkers } from "lightweight-charts";
import { apiRequest } from "../api";
import { toUnixSeconds } from "../utils/time";

function markerFor(label) {
  const time = toUnixSeconds(label.time ?? label.time_stamp);
  if (!time || !label.type) return null;
  const isHigh = label.type === "HH" || label.type === "LH";
  return {
    time,
    position: isHigh ? "aboveBar" : "belowBar",
    color: label.choch ? "#f59e0b" : label.bos ? "#38bdf8" : "#e2e8f0",
    shape: isHigh ? "arrowDown" : "arrowUp",
  };
}

export default function MarketStructure({ apiKey, symbol, timeframe, series, candleVersion, onUnauthorized }) {
  const markersRef = useRef(null);
  const boundSeries = useRef(null);

  useEffect(() => {
    if (!series) return undefined;
    if (boundSeries.current !== series) {
      markersRef.current = createSeriesMarkers(series, []);
      boundSeries.current = series;
    }

    let cancelled = false;

    async function pull() {
      try {
        const rows = await apiRequest(
          apiKey,
          `/market-structure/allPertimeframe?symbol=${encodeURIComponent(symbol)}&timeframe=${encodeURIComponent(timeframe)}&limit=1000`,
        );
        if (cancelled) return;
        const unique = new Map();
        for (const row of rows || []) {
          const marker = markerFor(row);
          if (!marker) continue;
          const current = unique.get(marker.time);
          const rank = marker.color === "#f59e0b" ? 3 : marker.color === "#38bdf8" ? 2 : 1;
          const currentRank = current ? (current.color === "#f59e0b" ? 3 : current.color === "#38bdf8" ? 2 : 1) : 0;
          if (!current || rank >= currentRank) unique.set(marker.time, marker);
        }
        const markers = [...unique.values()].sort((left, right) => left.time - right.time);
        markersRef.current?.setMarkers(markers);
      } catch (err) {
        if (err.status === 401) onUnauthorized?.();
      }
    }

    pull();
    const timer = setInterval(pull, 5000);
    return () => {
      cancelled = true;
      clearInterval(timer);
    };
  }, [apiKey, symbol, timeframe, candleVersion, series, onUnauthorized]);

  useEffect(() => () => markersRef.current?.setMarkers([]), []);

  return null;
}
