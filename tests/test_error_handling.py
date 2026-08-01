"""Tests for error handling utilities."""

import time

from app.affiliate.services.error_handling import (
    CircuitBreaker,
    CircuitBreakerError,
    CircuitState,
    RateLimiter,
    RetryExhaustedError,
    retry_with_backoff,
)


class TestCircuitBreaker:
    def test_initial_state_is_closed(self):
        cb = CircuitBreaker(failure_threshold=3, name="test")
        assert cb.state == CircuitState.CLOSED
        assert cb.allow_request() is True

    def test_records_success(self):
        cb = CircuitBreaker(failure_threshold=3, name="test")
        cb.record_failure()
        cb.record_failure()
        cb.record_success()
        assert cb.failure_count == 0
        assert cb.state == CircuitState.CLOSED

    def test_opens_after_threshold(self):
        cb = CircuitBreaker(failure_threshold=3, name="test")
        cb.record_failure()
        cb.record_failure()
        cb.record_failure()
        assert cb.state == CircuitState.OPEN
        assert cb.allow_request() is False

    def test_half_open_after_recovery_timeout(self):
        cb = CircuitBreaker(failure_threshold=2, recovery_timeout=0.1, name="test")
        cb.record_failure()
        cb.record_failure()
        assert cb.state == CircuitState.OPEN
        time.sleep(0.15)
        assert cb.state == CircuitState.HALF_OPEN
        assert cb.allow_request() is True

    def test_reset(self):
        cb = CircuitBreaker(failure_threshold=2, name="test")
        cb.record_failure()
        cb.record_failure()
        cb.reset()
        assert cb.state == CircuitState.CLOSED
        assert cb.failure_count == 0


class TestRateLimiter:
    def test_acquire_within_limit(self):
        limiter = RateLimiter(max_calls=5, period=1.0, name="test")
        assert limiter.acquire() is True
        assert limiter.acquire() is True
        assert limiter.acquire() is True

    def test_acquire_exceeds_limit(self):
        limiter = RateLimiter(max_calls=2, period=10.0, name="test")
        assert limiter.acquire() is True
        assert limiter.acquire() is True
        assert limiter.acquire() is False

    def test_wait_succeeds(self):
        limiter = RateLimiter(max_calls=1, period=0.1, name="test")
        limiter.acquire()
        assert limiter.wait(timeout=0.5) is True

    def test_available_tokens(self):
        limiter = RateLimiter(max_calls=3, period=10.0, name="test")
        assert limiter.available_tokens == 3
        limiter.acquire()
        assert limiter.available_tokens == 2


class TestRetryWithBackoff:
    def test_succeeds_first_try(self):
        call_count = 0

        def func():
            nonlocal call_count
            call_count += 1
            return "ok"

        result = retry_with_backoff(func, max_retries=3, base_delay=0.01)
        assert result == "ok"
        assert call_count == 1

    def test_retries_on_exception(self):
        call_count = 0

        def func():
            nonlocal call_count
            call_count += 1
            if call_count < 3:
                raise ValueError("fail")
            return "ok"

        result = retry_with_backoff(func, max_retries=3, base_delay=0.01)
        assert result == "ok"
        assert call_count == 3

    def test_exhausts_retries(self):
        def func():
            raise ValueError("always fail")

        try:
            retry_with_backoff(func, max_retries=2, base_delay=0.01)
            assert False, "Should have raised"
        except RetryExhaustedError as exc:
            assert exc.last_exception is not None
            assert isinstance(exc.last_exception, ValueError)

    def test_only_catches_specified_exceptions(self):
        def func():
            raise TypeError("wrong type")

        try:
            retry_with_backoff(
                func, max_retries=3, base_delay=0.01,
                exceptions=(ValueError,),
            )
            assert False, "Should have raised"
        except TypeError:
            pass
