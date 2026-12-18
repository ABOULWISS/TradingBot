import re


def normalize_symbol(symbol: str) -> str:
    value = (symbol or "").strip().upper()
    if not re.fullmatch(r"[A-Z0-9]{3,20}", value):
        raise ValueError("Invalid symbol")
    return value
