from datetime import datetime, timezone


def to_utc_datetime(value) -> datetime:
    """Accept a datetime, pandas timestamp, unix seconds, or unix milliseconds."""
    if value is None:
        raise ValueError("Missing timestamp")

    if hasattr(value, "to_pydatetime"):
        value = value.to_pydatetime()

    if isinstance(value, datetime):
        if value.tzinfo is None:
            return value.replace(tzinfo=timezone.utc)
        return value.astimezone(timezone.utc)

    if isinstance(value, str):
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
        if parsed.tzinfo is None:
            return parsed.replace(tzinfo=timezone.utc)
        return parsed.astimezone(timezone.utc)

    number = float(value)
    if number > 10**12:
        number = number / 1000.0
    return datetime.fromtimestamp(number, tz=timezone.utc)


def to_unix_seconds(value) -> int:
    return int(to_utc_datetime(value).timestamp())
