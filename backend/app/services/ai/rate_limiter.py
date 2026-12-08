"""Thread-safe sliding-window rate limiter for AI service calls."""

from __future__ import annotations

import threading
import time
from collections import deque
from collections.abc import Callable

from app.core.exceptions import AIRateLimitError


class GeminiRateLimitError(AIRateLimitError):
    """Raised when Gemini API requests exceed the configured sliding-window RPM limit."""


class RateLimiter:
    """Thread-safe sliding-window rate limiter."""

    def __init__(
        self,
        max_requests: int = 30,
        window_seconds: float = 60.0,
        *,
        clock: Callable[[], float] | None = None,
    ) -> None:
        if max_requests < 1:
            raise ValueError("max_requests must be >= 1.")
        if window_seconds <= 0:
            raise ValueError("window_seconds must be > 0.")

        self.max_requests = max_requests
        self.window_seconds = float(window_seconds)
        self._clock = clock or time.monotonic
        self._timestamps: deque[float] = deque()
        self._lock = threading.Lock()

    def _prune(self, now: float) -> None:
        cutoff = now - self.window_seconds
        while self._timestamps and self._timestamps[0] <= cutoff:
            self._timestamps.popleft()

    def acquire(self) -> None:
        """Record a request or raise GeminiRateLimitError if the window is full."""
        with self._lock:
            now = self._clock()
            self._prune(now)
            if len(self._timestamps) >= self.max_requests:
                oldest = self._timestamps[0]
                retry_after = max(0.01, round(self.window_seconds - (now - oldest), 2))
                raise GeminiRateLimitError(
                    f"Gemini rate limit exceeded ({self.max_requests} requests per "
                    f"{int(self.window_seconds)}s). Retry in {retry_after}s.",
                    details={
                        "limit": self.max_requests,
                        "window_seconds": self.window_seconds,
                        "retry_after_seconds": retry_after,
                    },
                )
            self._timestamps.append(now)

    def remaining(self) -> int:
        """Return remaining request capacity inside the active sliding window."""
        with self._lock:
            now = self._clock()
            self._prune(now)
            return max(0, self.max_requests - len(self._timestamps))

    def reset(self) -> None:
        """Clear all recorded request timestamps."""
        with self._lock:
            self._timestamps.clear()
