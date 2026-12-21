"""Simple optional in-memory cache with TTL and evaluation-safe bypass support."""

from time import monotonic


class TTLCache:
    def __init__(self, enabled: bool = False, ttl_seconds: int = 3600):
        self.enabled = enabled
        self.ttl_seconds = ttl_seconds
        self._items: dict[str, tuple[float, object]] = {}

    def get(self, key: str):
        if not self.enabled:
            return None
        item = self._items.get(key)
        if not item:
            return None
        expires_at, value = item
        if monotonic() >= expires_at:
            self._items.pop(key, None)
            return None
        return value

    def set(self, key: str, value: object) -> None:
        if self.enabled:
            self._items[key] = (monotonic() + self.ttl_seconds, value)

    def clear(self) -> None:
        self._items.clear()

