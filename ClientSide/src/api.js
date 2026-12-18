const API_URL = import.meta.env.VITE_API_URL || "http://127.0.0.1:8000";
const WS_URL = import.meta.env.VITE_WS_URL || "ws://127.0.0.1:8000";

function messageFrom(detail, status) {
  if (typeof detail === "string" && detail.trim()) return detail;
  if (status === 401) return "Unauthorized";
  return `Request failed (${status})`;
}

export async function apiRequest(apiKey, path, options = {}) {
  const response = await fetch(`${API_URL}${path}`, {
    method: options.method || "GET",
    headers: {
      "X-API-Key": apiKey,
      ...(options.body ? { "Content-Type": "application/json" } : {}),
    },
    body: options.body ? JSON.stringify(options.body) : undefined,
  });

  const text = await response.text();
  let payload = null;
  if (text) {
    try {
      payload = JSON.parse(text);
    } catch {
      payload = null;
    }
  }

  if (!response.ok) {
    const error = new Error(messageFrom(payload?.detail, response.status));
    error.status = response.status;
    throw error;
  }
  return payload;
}

export function openPriceSocket({ apiKey, symbol, timeframe, onCandle, onStatus, onError }) {
  const socket = new WebSocket(`${WS_URL}/ws/price`);
  let closedByUser = false;

  socket.addEventListener("open", () => {
    socket.send(JSON.stringify({ api_key: apiKey, symbol, timeframe }));
  });

  socket.addEventListener("message", (event) => {
    let payload;
    try {
      payload = JSON.parse(event.data);
    } catch {
      return;
    }
    if (payload.error) {
      onError?.(payload.error === "unauthorized" ? "API key was rejected." : "Price stream rejected the request.");
      onStatus?.("offline");
      socket.close();
      return;
    }
    onStatus?.(payload.source === "simulator" ? "simulator" : "live");
    onCandle?.(payload);
  });

  socket.addEventListener("close", () => {
    if (!closedByUser) onStatus?.("offline");
  });

  socket.addEventListener("error", () => {
    onStatus?.("offline");
  });

  return () => {
    closedByUser = true;
    socket.close();
  };
}
