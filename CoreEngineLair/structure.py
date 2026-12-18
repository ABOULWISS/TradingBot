"""Swing labeling shared by the engine, the ICT strategy, and the tests.

Break of structure is a swing that continues the current trend.
Change of character is the first swing that breaks the opposite side and flips it.
The first high and the first low stay unlabeled: one point is not a structure.
"""

from __future__ import annotations


def find_swings(highs: list[float], lows: list[float], lookback: int = 2) -> list[dict]:
    if lookback < 1:
        raise ValueError("Lookback must be at least 1")
    if len(highs) != len(lows):
        raise ValueError("High and low series must be the same length")

    swings = []
    last = len(highs) - lookback
    for index in range(lookback, last):
        high_window = highs[index - lookback : index + lookback + 1]
        low_window = lows[index - lookback : index + lookback + 1]
        if highs[index] == max(high_window):
            swings.append({"idx": index, "price": float(highs[index]), "kind": "high"})
        if lows[index] == min(low_window):
            swings.append({"idx": index, "price": float(lows[index]), "kind": "low"})

    swings.sort(key=lambda swing: (swing["idx"], 0 if swing["kind"] == "high" else 1))
    return swings


def label_swings(swings: list[dict]) -> tuple[list[dict], str]:
    last_high = None
    last_low = None
    trend = None
    labeled = []

    for swing in swings:
        price = float(swing["price"])
        kind = swing["kind"]

        if kind == "high":
            if last_high is None:
                last_high = price
                continue
            structure = "HH" if price > last_high else "LH"
            last_high = price
        elif kind == "low":
            if last_low is None:
                last_low = price
                continue
            structure = "HL" if price > last_low else "LL"
            last_low = price
        else:
            raise ValueError("Swing kind must be high or low")

        bos = False
        choch = False
        if structure == "HH":
            choch = trend == "bearish"
            bos = not choch
            trend = "bullish"
        elif structure == "LL":
            choch = trend == "bullish"
            bos = not choch
            trend = "bearish"
        elif structure == "HL" and trend is None:
            trend = "bullish"
        elif structure == "LH" and trend is None:
            trend = "bearish"

        labeled.append(
            {
                **swing,
                "price": price,
                "structure": structure,
                "bos": bos,
                "choch": choch,
                "direction": "bullish" if structure in ("HH", "HL") else "bearish",
            }
        )

    return labeled, trend or "sideways"


def labels_from_frame(frame, lookback: int, timeframe: str) -> tuple[list[dict], str]:
    if frame is None or len(frame) == 0:
        return [], "sideways"

    ordered = frame.reset_index(drop=True)
    swings = find_swings(
        [float(value) for value in ordered["High"].tolist()],
        [float(value) for value in ordered["Low"].tolist()],
        lookback,
    )
    labeled, trend = label_swings(swings)
    rows = []
    for item in labeled:
        candle = ordered.iloc[item["idx"]]
        rows.append(
            {
                "market_data_id": int(candle["MarketDataID"]),
                "timestamp": candle["Timestamp"],
                "structure_type": item["structure"],
                "direction": item["direction"],
                "timeframe": timeframe,
                "bos": item["bos"],
                "choch": item["choch"],
            }
        )
    return rows, trend
