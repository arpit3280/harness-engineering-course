"""Retry policy for model calls: which failures deserve another try, how many, and how long to wait."""
from __future__ import annotations

import random
import time
from typing import Callable

from .llm import ModelError


def with_retry(fn: Callable, attempts: int = 4, base_delay: float = 1.0, max_delay: float = 20.0,
               sleep: Callable[[float], None] = time.sleep, on_retry: Callable | None = None):
    """Call fn. On a retryable ModelError, wait and call again: `attempts` tries in total.

    Waits double each time (1s, 2s, 4s, ...) up to max_delay, with random jitter so that a
    hundred agents hit by the same outage do not all come back at the same instant.
    A Retry-After header from the server overrides our own guess.
    """
    for attempt in range(1, attempts + 1):
        try:
            return fn()
        except ModelError as error:
            if not error.retryable or attempt == attempts:
                raise
            delay = error.retry_after or min(base_delay * 2 ** (attempt - 1), max_delay) * random.uniform(0.5, 1.5)
            if on_retry:
                on_retry(attempt, delay, error)
            sleep(delay)
