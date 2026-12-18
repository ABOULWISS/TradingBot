import pandas as pd

from CoreEngineLair.timeframes import TIMEFRAME_RULES, normalize_timeframe


def resample_candles(frame: pd.DataFrame, timeframe: str) -> pd.DataFrame:
    timeframe = normalize_timeframe(timeframe)
    columns = [
        "MarketDataID",
        "Timestamp",
        "Open",
        "High",
        "Low",
        "Close",
        "Volume",
        "TimeFrame",
    ]
    if frame is None or frame.empty:
        return pd.DataFrame(columns=columns)

    working = frame.copy()
    working["Timestamp"] = pd.to_datetime(working["Timestamp"], utc=True)
    working = working.set_index("Timestamp").sort_index()
    aggregated = (
        working.resample(TIMEFRAME_RULES[timeframe], label="left", closed="left")
        .agg(
            {
                "MarketDataID": "first",
                "Open": "first",
                "High": "max",
                "Low": "min",
                "Close": "last",
                "Volume": "sum",
            }
        )
        .dropna(subset=["Open", "High", "Low", "Close"])
        .reset_index()
    )
    aggregated["TimeFrame"] = timeframe
    aggregated["MarketDataID"] = aggregated["MarketDataID"].astype(int)
    return aggregated[columns]
