import secrets


def api_key_is_valid(provided: str | None, expected: str | None) -> bool:
    if not provided or not expected:
        return False
    candidate = provided.strip()
    if len(candidate) != len(expected):
        return False
    return secrets.compare_digest(candidate, expected)
