import time
import threading


class RateLimiter:
    def __init__(self, limit: int, window_seconds: float):
        self.limit = limit
        self.window_seconds = window_seconds
        self._hits: list[float] = []
        self._lock = threading.Lock()

    def allow(self) -> bool:
        now = time.monotonic()
        with self._lock:
            self._hits = [hit for hit in self._hits if now - hit < self.window_seconds]
            if len(self._hits) >= self.limit:
                return False
            self._hits.append(now)
            return True
