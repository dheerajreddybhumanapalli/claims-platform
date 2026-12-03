"""Thread-safe in-process FIFO. The local default."""

import threading
from collections import deque


class InMemoryQueue:
    def __init__(self) -> None:
        self._q: deque[str] = deque()
        self._lock = threading.Lock()

    def publish(self, claim_id: str) -> None:
        with self._lock:
            self._q.append(claim_id)

    def consume(self) -> str | None:
        with self._lock:
            return self._q.popleft() if self._q else None

    def __len__(self) -> int:
        with self._lock:
            return len(self._q)
