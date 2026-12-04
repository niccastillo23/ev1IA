"""Scalability and sustainability utilities (IL3.4 / IE7).

Provides:
- ``TTLCache``: lightweight in-memory cache with time-to-live for external API
  results (e.g. daily UF value) and repeated FAQ responses to reduce latency
  and token consumption.
- ``StatelessTaskQueue``: FIFO queue with configurable exponential backoff for
  rate-limit (429) or transient timeout resilience, instrumented with spans.
"""

from __future__ import annotations

import time
import unicodedata
from collections import deque
from typing import Any, Callable, Optional

from src.observability import span


def normalize_cache_key(text: str) -> str:
    """Normalize a query string for deterministic FAQ cache matching."""
    cleaned = (text or "").strip().lower()
    cleaned = unicodedata.normalize("NFKD", cleaned)
    cleaned = "".join(c for c in cleaned if not unicodedata.combining(c))
    cleaned = "".join(c if (c.isalnum() or c.isspace()) else " " for c in cleaned)
    return " ".join(cleaned.split())


class TTLCache:
    """Simple in-memory key-value cache with per-entry TTL expiration."""

    def __init__(self, ttl_seconds: float = 300.0, max_size: int = 256):
        self.ttl_seconds = ttl_seconds
        self.max_size = max_size
        self._store: dict[str, tuple[float, Any]] = {}
        self.hits = 0
        self.misses = 0

    def get(self, key: str) -> Optional[Any]:
        entry = self._store.get(key)
        if entry is None:
            self.misses += 1
            return None
        expires_at, value = entry
        if time.monotonic() > expires_at:
            self._store.pop(key, None)
            self.misses += 1
            return None
        self.hits += 1
        return value

    def set(self, key: str, value: Any) -> None:
        if len(self._store) >= self.max_size and key not in self._store:
            # Evict oldest entry
            oldest_key = next(iter(self._store))
            self._store.pop(oldest_key, None)
        self._store[key] = (time.monotonic() + self.ttl_seconds, value)

    def clear(self) -> None:
        self._store.clear()
        self.hits = 0
        self.misses = 0

    @property
    def stats(self) -> dict:
        total = self.hits + self.misses
        return {
            "hits": self.hits,
            "misses": self.misses,
            "size": len(self._store),
            "hit_rate_pct": round((self.hits / total) * 100.0, 2) if total else 0.0,
        }


def run_with_backoff(
    fn: Callable[[], Any],
    max_retries: int = 3,
    base_delay_s: float = 0.5,
    retry_on: tuple[type[Exception], ...] = (Exception,),
) -> Any:
    """Execute ``fn`` with exponential backoff on transient failures."""
    last_exc: Optional[Exception] = None
    for attempt in range(max_retries):
        try:
            return fn()
        except retry_on as exc:
            last_exc = exc
            if attempt == max_retries - 1:
                raise
            time.sleep(base_delay_s * (2**attempt))
    if last_exc is not None:
        raise last_exc
    return None


class StatelessTaskQueue:
    """FIFO queue for pacing independent requests without exceeding rate limits."""

    def __init__(self, delay_between_tasks_s: float = 0.0):
        self._queue: deque = deque()
        self.delay_between_tasks_s = delay_between_tasks_s

    def enqueue(self, item: Any) -> None:
        self._queue.append(item)

    def process_all(self, worker: Callable[[Any], Any]) -> list[dict]:
        """Process all queued tasks sequentially with per-task span timing."""
        results = []
        with span("cola_completa", padre="solicitud"):
            idx = 0
            while self._queue:
                task = self._queue.popleft()
                idx += 1
                with span(f"tarea_cola_{idx}", padre="cola_completa"):
                    output = worker(task)
                    results.append({"task": task, "result": output})
                if self.delay_between_tasks_s > 0 and self._queue:
                    time.sleep(self.delay_between_tasks_s)
        return results
