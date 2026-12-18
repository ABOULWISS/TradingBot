# Trading Bot

Local desk for candle data, market-structure labels, and an optional MetaTrader 5 order route.

## Run

```text
venv\Scripts\pip install -r requirements.txt
venv\Scripts\python -m uvicorn FastAPiLayer.main:app --host 127.0.0.1 --port 8000
```

```text
cd ClientSide
npm install
npm run dev
```

Copy `.env.example` to `.env` and set the database password plus `API_KEY`. Copy `ClientSide/.env.example` to `ClientSide/.env` and use the same key as `VITE_API_KEY`. Restart both processes after changing either file.

The chart asks for the key once and keeps it in the browser tab. Every data route and the price socket require it. `GET /health` does not.

## What the process does

- `DataLair` owns Postgres. Candles are unique per symbol, timeframe, and open time. Structure labels are unique per candle, timeframe, and type. Passwords written through `AccountRepository` are PBKDF2 hashes.
- `CoreEngineLair` downloads a bounded Binance window, labels swings once, and stores only labels newer than the last saved one. Break of structure continues the current trend. Change of character is the swing that flips it. The ICT package calls that same function and does not send orders.
- `FastAPiLayer` is the only HTTP process. The order route is `/execution/order` and it refuses to run until `MT5_ACCOUNT`, `MT5_PASSWORD`, and `MT5_SERVER` are set. Volume is capped by `MAX_ORDER_VOLUME`, and the route allows five orders a minute.
- The browser loads one symbol and timeframe at a time, draws `HH` / `HL` / `LH` / `LL` on the candles, and subscribes to a Binance kline stream. A feed that is not a Binance spot symbol is marked `Simulator` and is not written into the candle table.

## Checks

```text
venv\Scripts\python -m pytest
```

If a broker password was ever saved in a source file, rotate it at the broker. The order route now reads that password from the environment only.
