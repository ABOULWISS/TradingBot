import { useCallback, useEffect, useState } from "react";
import { apiRequest } from "./api";
import CandleChart from "./Components/CandleChart";
import MarketStructure from "./Components/MarketStructure";
import Setups from "./Components/Setups";
import Zones from "./Components/Zones";
import "./App.css";

const STATUS_LABEL = {
  connecting: "Connecting",
  live: "Live",
  simulator: "Simulator",
  offline: "Offline",
};

const MARKET_GROUPS = [
  ["crypto", "Crypto"],
  ["forex", "Forex"],
  ["stock", "Stocks"],
];

export default function App() {
  const [apiKey, setApiKey] = useState(
    () => sessionStorage.getItem("tb_api_key") || import.meta.env.VITE_API_KEY || "",
  );
  const [draftKey, setDraftKey] = useState("");
  const [symbol, setSymbol] = useState(
    () => (import.meta.env.VITE_SYMBOL || "BTCUSDT").toUpperCase(),
  );
  const [draftSymbol, setDraftSymbol] = useState(symbol);
  const [timeframe, setTimeframe] = useState("1m");
  const [status, setStatus] = useState("connecting");
  const [candleVersion, setCandleVersion] = useState(0);
  const [chartApi, setChartApi] = useState(null);
  const [markets, setMarkets] = useState([]);

  const onReady = useCallback((api) => {
    setChartApi(api);
  }, []);

  const onLoaded = useCallback(() => {
    setCandleVersion((version) => version + 1);
  }, []);

  const onUnauthorized = useCallback(() => {
    sessionStorage.removeItem("tb_api_key");
    setApiKey("");
    setStatus("offline");
  }, []);

  const onStatus = useCallback((next) => {
    setStatus(next);
  }, []);

  useEffect(() => {
    if (!apiKey) return undefined;
    let cancelled = false;
    apiRequest(apiKey, "/markets")
      .then((payload) => {
        if (!cancelled) setMarkets(payload.markets || []);
      })
      .catch((error) => {
        if (error.status === 401) onUnauthorized();
      });
    return () => {
      cancelled = true;
    };
  }, [apiKey, onUnauthorized]);

  function saveKey(event) {
    event.preventDefault();
    const next = draftKey.trim();
    if (!next) return;
    sessionStorage.setItem("tb_api_key", next);
    setApiKey(next);
    setDraftKey("");
    setStatus("connecting");
  }

  function changeSymbol(event) {
    event.preventDefault();
    const next = draftSymbol.trim().toUpperCase();
    if (!/^[A-Z0-9]{3,20}$/.test(next)) return;
    setSymbol(next);
    setDraftSymbol(next);
  }

  function chooseMarket(event) {
    const next = event.target.value;
    if (!next) return;
    setSymbol(next);
    setDraftSymbol(next);
  }

  if (!apiKey) {
    return (
      <main className="gate">
        <form className="gate-card" onSubmit={saveKey}>
          <p className="eyebrow">Trading Bot</p>
          <h1>Connect the desk</h1>
          <p className="muted">Enter the API key from the server environment. It stays in this browser tab.</p>
          <label htmlFor="api-key">API key</label>
          <input
            id="api-key"
            type="password"
            autoComplete="off"
            value={draftKey}
            onChange={(event) => setDraftKey(event.target.value)}
          />
          <button type="submit">Continue</button>
        </form>
      </main>
    );
  }

  return (
    <main className="desk">
      <header className="topbar">
        <div>
          <p className="eyebrow">Trading Bot</p>
          <h1>{symbol}</h1>
          <p className="market-name">{markets.find((market) => market.symbol === symbol)?.name || "Custom symbol"}</p>
        </div>
        <form className="symbol-form" onSubmit={changeSymbol}>
          <label htmlFor="market">Market</label>
          <select id="market" value={markets.some((market) => market.symbol === symbol) ? symbol : ""} onChange={chooseMarket}>
            <option value="" disabled>Choose</option>
            {MARKET_GROUPS.map(([asset, label]) => (
              <optgroup key={asset} label={label}>
                {markets.filter((market) => market.asset === asset).map((market) => (
                  <option key={market.symbol} value={market.symbol}>
                    {market.symbol} · {market.name}
                  </option>
                ))}
              </optgroup>
            ))}
          </select>
          <label htmlFor="symbol">Symbol</label>
          <input
            id="symbol"
            value={draftSymbol}
            onChange={(event) => setDraftSymbol(event.target.value.toUpperCase())}
            spellCheck="false"
          />
          <button type="submit">Load</button>
        </form>
        <p className={`status ${status}`}>{STATUS_LABEL[status] || status}</p>
      </header>

      <CandleChart
        apiKey={apiKey}
        symbol={symbol}
        priceDigits={markets.find((market) => market.symbol === symbol)?.decimals ?? (symbol.endsWith("JPY") ? 3 : symbol.endsWith("USDT") ? 2 : symbol.length === 6 ? 5 : 2)}
        timeframe={timeframe}
        onTimeframeChange={setTimeframe}
        onReady={onReady}
        onLoaded={onLoaded}
        onUnauthorized={onUnauthorized}
        onStatus={onStatus}
      />

      <MarketStructure
        apiKey={apiKey}
        symbol={symbol}
        timeframe={timeframe}
        series={chartApi?.series ?? null}
        candleVersion={candleVersion}
        onUnauthorized={onUnauthorized}
      />
      <Zones
        apiKey={apiKey}
        symbol={symbol}
        timeframe={timeframe}
        series={chartApi?.series ?? null}
        onUnauthorized={onUnauthorized}
      />
      <Setups
        apiKey={apiKey}
        symbol={symbol}
        timeframe={timeframe}
        series={chartApi?.series ?? null}
        onUnauthorized={onUnauthorized}
      />
    </main>
  );
}
