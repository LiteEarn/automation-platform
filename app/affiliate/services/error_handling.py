"""Error handling utilities for the affiliate engine.

Provides retry logic, circuit breaker, rate limiter, and timeout handling.
"""

from __future__ import annotations

import time
import threading
from enum import Enum
from typing import Any, Callable

from loguru import logger


class CircuitState(str, Enum):
    """Circuit breaker states."""

    CLOSED = "closed"
    OPEN = "open"
    HALF_OPEN = "half_open"


class CircuitBreakerError(Exception):
    """Raised when the circuit breaker is open."""


class RateLimitError(Exception):
    """Raised when rate limit is exceeded."""


class RetryExhaustedError(Exception):
    """Raised when all retry attempts are exhausted."""

    def __init__(self, message: str, last_exception: Exception | None = None) -> None:
        super().__init__(message)
        self.last_exception = last_exception


class CircuitBreaker:
    """Circuit breaker pattern implementation.

    Prevents repeated calls to a failing provider. After a configurable
    number of failures, the circuit "opens" and blocks further calls
    for a cooldown period.
    """

    def __init__(
        self,
        failure_threshold: int = 5,
        recovery_timeout: float = 60.0,
        name: str = "default",
    ) -> None:
        self._name = name
        self._failure_threshold = failure_threshold
        self._recovery_timeout = recovery_timeout
        self._failure_count = 0
        self._state = CircuitState.CLOSED
        self._last_failure_time: float = 0.0
        self._lock = threading.Lock()

    @property
    def state(self) -> CircuitState:
        """Current state of the circuit breaker."""
        with self._lock:
            if self._state == CircuitState.OPEN:
                if time.monotonic() - self._last_failure_time >= self._recovery_timeout:
                    self._state = CircuitState.HALF_OPEN
            return self._state

    @property
    def failure_count(self) -> int:
        """Current consecutive failure count."""
        return self._failure_count

    def allow_request(self) -> bool:
        """Check if a request is allowed through the circuit breaker."""
        state = self.state
        if state == CircuitState.CLOSED:
            return True
        if state == CircuitState.HALF_OPEN:
            return True
        return False

    def record_success(self) -> None:
        """Record a successful call."""
        with self._lock:
            self._failure_count = 0
            self._state = CircuitState.CLOSED

    def record_failure(self) -> None:
        """Record a failed call."""
        with self._lock:
            self._failure_count += 1
            self._last_failure_time = time.monotonic()
            if self._failure_count >= self._failure_threshold:
                self._state = CircuitState.OPEN
                logger.warning(
                    "CircuitBreaker '{}': opened after {} failures",
                    self._name, self._failure_count,
                )

    def reset(self) -> None:
        """Manually reset the circuit breaker."""
        with self._lock:
            self._failure_count = 0
            self._state = CircuitState.CLOSED
            self._last_failure_time = 0.0


class RateLimiter:
    """Token bucket rate limiter.

    Limits the number of requests per time window to avoid
    overwhelming provider APIs.
    """

    def __init__(
        self,
        max_calls: int = 10,
        period: float = 1.0,
        name: str = "default",
    ) -> None:
        self._name = name
        self._max_calls = max_calls
        self._period = period
        self._tokens = max_calls
        self._last_refill = time.monotonic()
        self._lock = threading.Lock()

    def acquire(self) -> bool:
        """Try to acquire a rate limit token.

        Returns True if a token was acquired, False if rate limited.
        """
        with self._lock:
            now = time.monotonic()
            elapsed = now - self._last_refill
            if elapsed >= self._period:
                self._tokens = self._max_calls
                self._last_refill = now

            if self._tokens > 0:
                self._tokens -= 1
                return True
            return False

    def wait(self, timeout: float = 30.0) -> bool:
        """Wait until a token is available or timeout.

        Returns True if a token was acquired, False on timeout.
        """
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            if self.acquire():
                return True
            time.sleep(0.1)
        logger.warning("RateLimiter '{}': timeout after {}s", self._name, timeout)
        return False

    @property
    def available_tokens(self) -> int:
        """Current number of available tokens."""
        with self._lock:
            now = time.monotonic()
            elapsed = now - self._last_refill
            if elapsed >= self._period:
                return self._max_calls
            return self._tokens


def retry_with_backoff(
    func: Callable[..., Any],
    *args: Any,
    max_retries: int = 3,
    base_delay: float = 1.0,
    max_delay: float = 30.0,
    backoff_factor: float = 2.0,
    exceptions: tuple[type[Exception], ...] = (Exception,),
    **kwargs: Any,
) -> Any:
    """Execute a function with exponential backoff retry.

    Args:
        func: The function to execute.
        *args: Positional arguments for the function.
        max_retries: Maximum number of retry attempts.
        base_delay: Initial delay between retries in seconds.
        max_delay: Maximum delay between retries in seconds.
        backoff_factor: Multiplier for delay on each retry.
        exceptions: Tuple of exception types to catch and retry.

    Returns:
        The function's return value.

    Raises:
        RetryExhaustedError: If all retries are exhausted.
    """
    last_exception: Exception | None = None

    for attempt in range(max_retries + 1):
        try:
            return func(*args, **kwargs)
        except exceptions as exc:
            last_exception = exc
            if attempt < max_retries:
                delay = min(base_delay * (backoff_factor ** attempt), max_delay)
                logger.debug(
                    "Retry attempt {}/{} failed: {}. Retrying in {:.1f}s",
                    attempt + 1, max_retries, exc, delay,
                )
                time.sleep(delay)

    raise RetryExhaustedError(
        f"All {max_retries} retries exhausted",
        last_exception=last_exception,
    )
