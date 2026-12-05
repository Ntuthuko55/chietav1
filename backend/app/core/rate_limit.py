"""Small per-process limiter for the single-instance development deployment."""

from collections import defaultdict, deque
from time import monotonic


class SlidingWindowLimiter:
    def __init__(self) -> None:
        self._events: dict[str, deque[float]] = defaultdict(deque)

    def allow(self, key: str, limit: int, window_seconds: int = 60) -> bool:
        now = monotonic()
        events = self._events[key]
        while events and now - events[0] >= window_seconds:
            events.popleft()
        if len(events) >= limit:
            return False
        events.append(now)
        if len(self._events) > 10_000:
            expired_keys = [
                event_key
                for event_key, queue in self._events.items()
                if not queue or now - queue[-1] >= window_seconds
            ]
            for event_key in expired_keys:
                self._events.pop(event_key, None)
        return True
