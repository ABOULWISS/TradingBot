"""Order blocks and order-flow zones.

An order block is the last opposing candle before a displacement candle that
closes through the previous swing. An order-flow zone is a run of candles whose
taker-buy volume is heavily one-sided (imbalance) or is absorbed inside a
small range. Both zones begin on that origin candle.
"""

from __future__ import annotations

from CoreEngineLair.structure import find_swings

IMBALANCE_RATIO = 0.55
ABSORPTION_RATIO = 0.35
VOLUME_MULTIPLE = 1.5
RANGE_MULTIPLE = 0.6
MAX_ZONES = 8


def detect_order_blocks(candles: list[dict], lookback: int = 2) -> list[dict]:
    if len(candles) < lookback * 2 + 3:
        return []

    swings = find_swings(
        [float(candle["high"]) for candle in candles],
        [float(candle["low"]) for candle in candles],
        lookback,
    )
    atr = _atr(candles) or 1.0
    blocks = []
    last_high = None
    last_low = None

    for swing in swings:
        if swing["kind"] == "high":
            if last_high is not None and swing["price"] > last_high["price"]:
                block = _block_from_break(candles, last_high, swing["idx"], atr, "bullish")
                if block:
                    blocks.append(block)
            last_high = swing
        else:
            if last_low is not None and swing["price"] < last_low["price"]:
                block = _block_from_break(candles, last_low, swing["idx"], atr, "bearish")
                if block:
                    blocks.append(block)
            last_low = swing

    _mark_lifecycle(candles, blocks, body=True)
    return [zone for zone in blocks if not zone["broken"]][-MAX_ZONES:]


def detect_order_flow(candles: list[dict]) -> list[dict]:
    volumes = [float(candle["volume"]) for candle in candles if candle.get("volume")]
    if len(volumes) < 10:
        return []
    if not any(candle.get("taker_buy") is not None for candle in candles):
        return []

    median_volume = _median(volumes) or 1.0
    median_range = _median(
        [float(candle["high"]) - float(candle["low"]) for candle in candles]
    ) or 1.0

    marked = []
    for index, candle in enumerate(candles):
        taker_buy = candle.get("taker_buy")
        volume = float(candle.get("volume") or 0)
        if taker_buy is None or volume <= 0:
            marked.append(None)
            continue
        delta = float(taker_buy) - (volume - float(taker_buy))
        ratio = delta / volume
        span = float(candle["high"]) - float(candle["low"])
        kind = None
        if abs(ratio) >= IMBALANCE_RATIO and volume >= median_volume * VOLUME_MULTIPLE:
            kind = "imbalance"
        elif (
            volume >= median_volume * VOLUME_MULTIPLE
            and span <= median_range * RANGE_MULTIPLE
            and abs(ratio) >= ABSORPTION_RATIO
        ):
            kind = "absorption"
        if kind is None:
            marked.append(None)
            continue
        marked.append(
            {
                "index": index,
                "direction": "bullish" if delta > 0 else "bearish",
                "kind": kind,
                "delta": delta,
                "ratio": ratio,
            }
        )

    clusters = []
    current = None
    for item in marked:
        if item is None:
            if current:
                clusters.append(current)
                current = None
            continue
        if (
            current
            and current["direction"] == item["direction"]
            and current["kind"] == item["kind"]
            and item["index"] == current["end"] + 1
        ):
            current["end"] = item["index"]
            current["delta"] += item["delta"]
            continue
        if current:
            clusters.append(current)
        current = {**item, "end": item["index"]}
    if current:
        clusters.append(current)

    zones = [_flow_zone(candles, cluster) for cluster in clusters]
    _mark_lifecycle(candles, zones, body=False)
    return [zone for zone in zones if not zone["broken"]][-MAX_ZONES:]


def _block_from_break(candles, previous_swing, swing_index, atr, direction):
    level = previous_swing["price"]
    break_index = None
    for index in range(previous_swing["idx"] + 1, swing_index + 1):
        close = float(candles[index]["close"])
        if direction == "bullish" and close > level:
            break_index = index
            break
        if direction == "bearish" and close < level:
            break_index = index
            break
    if break_index is None or break_index == 0:
        return None

    impulse = candles[break_index]
    impulse_range = float(impulse["high"]) - float(impulse["low"])
    if impulse_range < atr * 1.2:
        return None

    has_gap = False
    if break_index + 1 < len(candles):
        if direction == "bullish":
            has_gap = float(candles[break_index + 1]["low"]) > float(candles[break_index - 1]["high"])
        else:
            has_gap = float(candles[break_index + 1]["high"]) < float(candles[break_index - 1]["low"])
    if not has_gap and impulse_range < atr * 1.8:
        return None

    origin = _last_opposing_candle(candles, break_index, direction)
    if origin is None:
        return None
    candle = candles[origin]
    body_high = max(float(candle["open"]), float(candle["close"]))
    body_low = min(float(candle["open"]), float(candle["close"]))
    if body_high <= body_low:
        return None
    zone = _zone(
        candle,
        origin,
        direction,
        body_high,
        body_low,
        kind="order_block",
    )
    # The displacement candle confirms the block. Mitigation starts on the candle after it.
    zone["scan_from"] = break_index + 1
    return zone


def _last_opposing_candle(candles, break_index, direction):
    for index in range(break_index - 1, -1, -1):
        candle = candles[index]
        bearish = float(candle["close"]) < float(candle["open"])
        if direction == "bullish" and bearish:
            return index
        if direction == "bearish" and not bearish and float(candle["close"]) > float(candle["open"]):
            return index
    return None


def _flow_zone(candles, cluster):
    group = candles[cluster["index"] : cluster["end"] + 1]
    origin = group[0]
    zone_high = max(float(candle["high"]) for candle in group)
    zone_low = min(float(candle["low"]) for candle in group)
    zone = _zone(origin, cluster["index"], cluster["direction"], zone_high, zone_low, kind=cluster["kind"])
    zone["delta"] = cluster["delta"]
    zone["ratio"] = cluster["ratio"]
    zone["scan_from"] = cluster["end"] + 1
    return zone


def _zone(candle, index, direction, zone_high, zone_low, kind):
    return {
        "index": index,
        "market_data_id": candle.get("id"),
        "time": candle.get("time"),
        "direction": direction,
        "kind": kind,
        "open": float(candle["open"]),
        "close": float(candle["close"]),
        "high": float(candle["high"]),
        "low": float(candle["low"]),
        "zone_high": float(zone_high),
        "zone_low": float(zone_low),
        "delta": None,
        "ratio": None,
        "mitigated": False,
        "broken": False,
        "end_time": None,
        "scan_from": index + 1,
    }


def _mark_lifecycle(candles, zones, body: bool):
    for zone in zones:
        start = zone.get("scan_from", zone["index"] + 1)
        for index in range(start, len(candles)):
            candle = candles[index]
            close = float(candle["close"])
            high = float(candle["high"])
            low = float(candle["low"])
            if zone["direction"] == "bullish":
                if close < float(zone["low"] if body else zone["zone_low"]):
                    zone["broken"] = True
                    zone["end_time"] = candle.get("time")
                    break
                top = zone["zone_high"]
                bottom = zone["zone_low"]
                if low <= top and high >= bottom:
                    zone["mitigated"] = True
                    zone["end_time"] = candle.get("time")
                    break
            else:
                if close > float(zone["high"] if body else zone["zone_high"]):
                    zone["broken"] = True
                    zone["end_time"] = candle.get("time")
                    break
                if high >= zone["zone_low"] and low <= zone["zone_high"]:
                    zone["mitigated"] = True
                    zone["end_time"] = candle.get("time")
                    break


def _median(values: list[float]) -> float:
    if not values:
        return 0.0
    ordered = sorted(values)
    middle = len(ordered) // 2
    if len(ordered) % 2:
        return float(ordered[middle])
    return float(ordered[middle - 1] + ordered[middle]) / 2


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
