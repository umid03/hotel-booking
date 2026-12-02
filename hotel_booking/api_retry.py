"""Retry transient client operations with backoff, jitter, and a deadline."""
from __future__ import annotations

import random
import time
from typing import Callable, TypeVar

BASE_MS = 100
CEILING_MS = 3200

T = TypeVar("T")


def with_backoff(
    operation: Callable[[], T],
    deadline_ms: int,
    wait: Callable[[int], int] | None = None,
    sleep: Callable[[int], None] | None = None,
    now: Callable[[], float] | None = None,
    retryable: Callable[[Exception], bool] | None = None,
) -> T:
    """Retry transient failures until success or until another wait exceeds the deadline."""
    if deadline_ms < 0:
        raise ValueError("Retry deadline must not be negative.")

    wait = wait or (lambda ceiling: random.randint(0, ceiling))
    sleep = sleep or (lambda milliseconds: time.sleep(milliseconds / 1000))
    now = now or (lambda: time.monotonic() * 1000)
    if retryable is None:
        retryable = lambda error: isinstance(error, (TimeoutError, ConnectionError))

    started = now()
    ceiling = BASE_MS
    while True:
        try:
            return operation()
        except Exception as error:
            if not retryable(error):
                raise
            pause = wait(ceiling)
            if not 0 <= pause <= ceiling:
                raise ValueError("Retry wait must be between zero and its ceiling.")
            elapsed = now() - started
            if elapsed >= deadline_ms or elapsed + pause > deadline_ms:
                raise
            sleep(pause)
            if now() - started >= deadline_ms:
                raise
            ceiling = min(ceiling * 2, CEILING_MS)
