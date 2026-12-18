"""Backward-compatible wrapper around the single swing implementation."""

from CoreEngineLair.structure import find_swings, label_swings


class MarketStructure:
    def __init__(self, data, lookback: int = 2):
        self.data = data
        self.lookback = lookback
        self.swing_highs = []
        self.swing_lows = []
        self.labels = []
        self.trend = None

    def find_swings(self):
        highs, lows = _series(self.data)
        swings = find_swings(highs, lows, self.lookback)
        self.swing_highs = [(item["idx"], item["price"]) for item in swings if item["kind"] == "high"]
        self.swing_lows = [(item["idx"], item["price"]) for item in swings if item["kind"] == "low"]
        return self.swing_highs, self.swing_lows

    def label_swings(self):
        highs, lows = _series(self.data)
        labeled, self.trend = label_swings(find_swings(highs, lows, self.lookback))
        self.labels = []
        for item in labeled:
            self.labels.append(
                {
                    "type": "SH" if item["kind"] == "high" else "SL",
                    "idx": item["idx"],
                    "price": item["price"],
                    "structure": item["structure"],
                    "bos": item["bos"],
                    "choch": item["choch"],
                    "direction": item["direction"],
                }
            )
        return self.labels

    def get_trend(self):
        if self.trend is None:
            self.label_swings()
        return self.trend

    def run(self):
        self.find_swings()
        self.label_swings()
        return self.labels, self.trend


def _series(data):
    if hasattr(data, "columns"):
        columns = {str(column).lower(): column for column in data.columns}
        return (
            [float(value) for value in data[columns["high"]].tolist()],
            [float(value) for value in data[columns["low"]].tolist()],
        )
    raise ValueError("Market structure data must be a table with high and low columns")
