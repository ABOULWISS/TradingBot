"""ICT entry from the pieces that have to agree.

Bias comes from the swings before the raid. A bullish idea needs sell-side
liquidity swept, then a bullish fair value gap. The entry is the overlap of
that gap and the 62% to 79% retracement. The stop sits beyond the sweep.
The target is the next buy-side pool, then the impulse high, then two times
the risk.
"""

from __future__ import annotations

from CoreEngineLair.structure import find_swings

OTE_NEAR = 0.62
OTE_FAR = 0.79
EQUILIBRIUM = 0.50


def detect_setup(candles: list[dict], lookback: int = 2) -> dict | None:
    if len(candles) < lookback * 2 + 8:
        return None

    swings = find_swings(
        [float(candle["high"]) for candle in candles],
        [float(candle["low"]) for candle in candles],
        lookback,
    )
    if len(swings) < 4:
        return None

    atr = _atr(candles) or 1.0
    pools = _pools(swings, atr)
    if not pools:
        return None

    fallback = None
    for pool in reversed(pools):
        for sweep in reversed(_sweeps(candles, pool)):
            direction = _bias_before(swings, sweep["index"])
            if direction == "bullish" and pool["side"] != "sell-side":
                continue
            if direction == "bearish" and pool["side"] != "buy-side":
                continue
            if direction not in ("bullish", "bearish"):
                continue
            gap = _fair_value_gap(candles, sweep["index"], direction, atr)
            if gap is None:
                continue
            setup = _build(candles, pools, pool, sweep, gap, direction, atr)
            if setup is None:
                continue
            if setup["status"] in ("pending", "active"):
                return setup
            if setup["status"] != "expired" and fallback is None:
                fallback = setup
    return fallback


def _pools(swings: list[dict], atr: float) -> list[dict]:
    tolerance = max(atr * 0.25, 1e-8)
    pools = []
    for side, kind in (("buy-side", "high"), ("sell-side", "low")):
        points = [swing for swing in swings if swing["kind"] == kind]
        used = set()
        for index, point in enumerate(points):
            if index in used:
                continue
            group = [point]
            for other_index in range(index + 1, len(points)):
                other = points[other_index]
                if abs(other["price"] - point["price"]) > tolerance:
                    continue
                # A later swing that runs past the pool is the raid, not another equal high or low.
                if side == "sell-side" and other["price"] < min(item["price"] for item in group):
                    continue
                if side == "buy-side" and other["price"] > max(item["price"] for item in group):
                    continue
                group.append(other)
                used.add(other_index)
            if len(group) < 2:
                continue
            prices = [item["price"] for item in group]
            pools.append(
                {
                    "side": side,
                    "price": max(prices) if side == "buy-side" else min(prices),
                    "armed_index": group[1]["idx"],
                    "time": None,
                }
            )
    return pools


def _sweeps(candles: list[dict], pool: dict) -> list[dict]:
    found = []
    level = float(pool["price"])
    for index in range(pool["armed_index"] + 1, len(candles)):
        candle = candles[index]
        low = float(candle["low"])
        high = float(candle["high"])
        close = float(candle["close"])
        if pool["side"] == "sell-side" and low < level and close > level:
            found.append({"index": index, "price": low, "time": candle.get("time")})
        if pool["side"] == "buy-side" and high > level and close < level:
            found.append({"index": index, "price": high, "time": candle.get("time")})
    return found


def _bias_before(swings: list[dict], index: int) -> str | None:
    prior = [swing for swing in swings if swing["idx"] < index]
    highs = [swing["price"] for swing in prior if swing["kind"] == "high"]
    lows = [swing["price"] for swing in prior if swing["kind"] == "low"]
    bullish = len(highs) >= 2 and highs[-1] > highs[-2]
    bearish = len(lows) >= 2 and lows[-1] < lows[-2]
    if bullish and not bearish:
        return "bullish"
    if bearish and not bullish:
        return "bearish"
    if bullish and bearish and prior:
        return "bullish" if prior[-1]["kind"] == "high" else "bearish"
    return None


def _fair_value_gap(candles: list[dict], sweep_index: int, direction: str, atr: float) -> dict | None:
    last = min(len(candles) - 1, sweep_index + 12)
    for index in range(max(sweep_index, 1), last):
        previous = candles[index - 1]
        middle = candles[index]
        nxt = candles[index + 1]
        span = float(middle["high"]) - float(middle["low"])
        if span < atr:
            continue
        if direction == "bullish":
            if float(middle["close"]) <= float(middle["open"]):
                continue
            if float(nxt["low"]) <= float(previous["high"]):
                continue
            return {
                "index": index,
                "id": middle.get("id"),
                "time": middle.get("time"),
                "low": float(previous["high"]),
                "high": float(nxt["low"]),
            }
        if float(middle["close"]) >= float(middle["open"]):
            continue
        if float(nxt["high"]) >= float(previous["low"]):
            continue
        return {
            "index": index,
            "id": middle.get("id"),
            "time": middle.get("time"),
            "low": float(nxt["high"]),
            "high": float(previous["low"]),
        }
    return None


def _build(candles, pools, pool, sweep, gap, direction: str, atr: float) -> dict | None:
    window = candles[sweep["index"] : gap["index"] + 2]
    if direction == "bullish":
        range_low = min(float(sweep["price"]), min(float(candle["low"]) for candle in window))
        range_high = max(float(candle["high"]) for candle in window)
    else:
        range_high = max(float(sweep["price"]), max(float(candle["high"]) for candle in window))
        range_low = min(float(candle["low"]) for candle in window)
    span = range_high - range_low
    if span <= 0:
        return None

    if direction == "bullish":
        ote_high = range_high - span * OTE_NEAR
        ote_low = range_high - span * OTE_FAR
        equilibrium = range_high - span * EQUILIBRIUM
    else:
        ote_low = range_low + span * OTE_NEAR
        ote_high = range_low + span * OTE_FAR
        equilibrium = range_low + span * EQUILIBRIUM

    overlap_low = max(gap["low"], ote_low)
    overlap_high = min(gap["high"], ote_high)
    if overlap_high > overlap_low:
        entry = (overlap_low + overlap_high) / 2
    else:
        entry = (gap["low"] + gap["high"]) / 2
        if not (ote_low <= entry <= ote_high):
            return None

    buffer = max(span * 0.02, atr * 0.05)
    if direction == "bullish":
        stop = range_low - buffer
        if not (stop < entry < equilibrium):
            return None
    else:
        stop = range_high + buffer
        if not (equilibrium < entry < stop):
            return None

    risk = abs(entry - stop)
    target = _target(entry, risk, direction, pools, range_low, range_high)
    if target is None:
        return None

    setup = {
        "market_data_id": gap.get("id"),
        "time": gap.get("time"),
        "end_time": None,
        "direction": direction,
        "status": "pending",
        "entry": entry,
        "stop": stop,
        "target": target,
        "ote_high": ote_high,
        "ote_low": ote_low,
        "equilibrium": equilibrium,
        "ote_time": sweep.get("time"),
        "fvg_high": gap["high"],
        "fvg_low": gap["low"],
        "swept_price": float(pool["price"]),
        "swept_side": pool["side"],
        "swept_time": sweep.get("time"),
        "reward_risk": abs(target - entry) / risk,
    }
    _mark_status(candles, setup, gap["index"])
    return setup


def _target(entry, risk, direction, pools, range_low, range_high) -> float | None:
    if risk <= 0:
        return None
    if direction == "bullish":
        draws = [pool["price"] for pool in pools if pool["side"] == "buy-side" and pool["price"] >= entry + risk]
        if draws:
            return min(draws)
        if range_high >= entry + risk:
            return range_high
        return entry + 2 * risk
    draws = [pool["price"] for pool in pools if pool["side"] == "sell-side" and pool["price"] <= entry - risk]
    if draws:
        return max(draws)
    if range_low <= entry - risk:
        return range_low
    return entry - 2 * risk


def _mark_status(candles: list[dict], setup: dict, gap_index: int) -> None:
    filled = False
    for candle in candles[gap_index + 2 :]:
        high = float(candle["high"])
        low = float(candle["low"])
        if setup["direction"] == "bullish":
            if low <= setup["stop"]:
                setup["status"] = "stopped"
                setup["end_time"] = candle.get("time")
                return
            if not filled and high >= setup["target"]:
                setup["status"] = "expired"
                setup["end_time"] = candle.get("time")
                return
            if low <= setup["entry"]:
                filled = True
                setup["status"] = "active"
            if filled and high >= setup["target"]:
                setup["status"] = "target"
                setup["end_time"] = candle.get("time")
                return
        else:
            if high >= setup["stop"]:
                setup["status"] = "stopped"
                setup["end_time"] = candle.get("time")
                return
            if not filled and low <= setup["target"]:
                setup["status"] = "expired"
                setup["end_time"] = candle.get("time")
                return
            if high >= setup["entry"]:
                filled = True
                setup["status"] = "active"
            if filled and low <= setup["target"]:
                setup["status"] = "target"
                setup["end_time"] = candle.get("time")
                return


def _atr(candles: list[dict], period: int = 14) -> float:
    if not candles:
        return 0.0
    true_ranges = []
    previous_close = float(candles[0]["close"])
    for index, candle in enumerate(candles):
        high = float(candle["high"])
        low = float(candle["low"])
        if index == 0:
            true_ranges.append(high - low)
        else:
            true_ranges.append(max(high - low, abs(high - previous_close), abs(low - previous_close)))
        previous_close = float(candle["close"])
    window = true_ranges[-period:]
    return sum(window) / len(window)
