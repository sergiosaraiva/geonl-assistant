"""
Resilience patterns for external service calls.

Provides retry logic with exponential backoff and circuit breaker pattern.
"""
import asyncio
import logging
import time
from dataclasses import dataclass, field
from enum import Enum
from functools import wraps
from typing import Any, Callable, TypeVar

from tenacity import (
    AsyncRetrying,
    RetryError,
    retry_if_exception_type,
    stop_after_attempt,
    wait_exponential,
)

logger = logging.getLogger(__name__)

T = TypeVar("T")


class CircuitState(Enum):
    """Circuit breaker states."""
    CLOSED = "closed"  # Normal operation
    OPEN = "open"  # Failing, reject requests
    HALF_OPEN = "half_open"  # Testing if service recovered


@dataclass
class CircuitBreakerConfig:
    """Configuration for circuit breaker."""
    failure_threshold: int = 5  # Failures before opening
    recovery_timeout: float = 30.0  # Seconds before trying again
    half_open_max_calls: int = 3  # Test calls in half-open state


@dataclass
class CircuitBreakerState:
    """Internal state for circuit breaker."""
    state: CircuitState = CircuitState.CLOSED
    failure_count: int = 0
    last_failure_time: float = 0.0
    half_open_calls: int = 0
    _lock: asyncio.Lock = field(default_factory=asyncio.Lock)


class CircuitBreaker:
    """
    Circuit breaker pattern implementation.

    Prevents cascading failures by temporarily blocking calls to
    a failing service, giving it time to recover.
    """

    def __init__(self, name: str, config: CircuitBreakerConfig | None = None):
        self.name = name
        self.config = config or CircuitBreakerConfig()
        self._state = CircuitBreakerState()

    @property
    def state(self) -> CircuitState:
        """Get current circuit state."""
        return self._state.state

    @property
    def is_closed(self) -> bool:
        """Check if circuit is closed (allowing requests)."""
        return self._state.state == CircuitState.CLOSED

    async def _check_state_transition(self) -> None:
        """Check if we should transition states based on timeout."""
        if self._state.state == CircuitState.OPEN:
            time_since_failure = time.monotonic() - self._state.last_failure_time
            if time_since_failure >= self.config.recovery_timeout:
                self._state.state = CircuitState.HALF_OPEN
                self._state.half_open_calls = 0
                logger.info(f"Circuit breaker '{self.name}' transitioning to HALF_OPEN")

    async def record_success(self) -> None:
        """Record a successful call."""
        async with self._state._lock:
            if self._state.state == CircuitState.HALF_OPEN:
                self._state.half_open_calls += 1
                if self._state.half_open_calls >= self.config.half_open_max_calls:
                    self._state.state = CircuitState.CLOSED
                    self._state.failure_count = 0
                    logger.info(f"Circuit breaker '{self.name}' CLOSED after successful recovery")
            elif self._state.state == CircuitState.CLOSED:
                # Reset failure count on success
                self._state.failure_count = 0

    async def record_failure(self) -> None:
        """Record a failed call."""
        async with self._state._lock:
            self._state.failure_count += 1
            self._state.last_failure_time = time.monotonic()

            if self._state.state == CircuitState.HALF_OPEN:
                # Immediately open on failure during half-open
                self._state.state = CircuitState.OPEN
                logger.warning(f"Circuit breaker '{self.name}' OPEN after half-open failure")
            elif self._state.failure_count >= self.config.failure_threshold:
                self._state.state = CircuitState.OPEN
                logger.warning(
                    f"Circuit breaker '{self.name}' OPEN after {self._state.failure_count} failures"
                )

    async def can_execute(self) -> bool:
        """Check if a call can be executed."""
        async with self._state._lock:
            await self._check_state_transition()

            if self._state.state == CircuitState.CLOSED:
                return True
            elif self._state.state == CircuitState.HALF_OPEN:
                return True  # Allow test calls
            else:  # OPEN
                return False


class CircuitOpenError(Exception):
    """Raised when circuit breaker is open."""
    pass


def with_retry(
    max_attempts: int = 3,
    min_wait: float = 1.0,
    max_wait: float = 10.0,
    retry_exceptions: tuple = (Exception,),
) -> Callable:
    """
    Decorator for async functions with retry logic.

    Args:
        max_attempts: Maximum number of retry attempts
        min_wait: Minimum wait time between retries (seconds)
        max_wait: Maximum wait time between retries (seconds)
        retry_exceptions: Tuple of exceptions that trigger retry

    Returns:
        Decorated function with retry logic
    """
    def decorator(func: Callable[..., T]) -> Callable[..., T]:
        @wraps(func)
        async def wrapper(*args: Any, **kwargs: Any) -> T:
            try:
                async for attempt in AsyncRetrying(
                    stop=stop_after_attempt(max_attempts),
                    wait=wait_exponential(multiplier=1, min=min_wait, max=max_wait),
                    retry=retry_if_exception_type(retry_exceptions),
                    reraise=True,
                ):
                    with attempt:
                        return await func(*args, **kwargs)
            except RetryError as e:
                # Re-raise the last exception
                raise e.last_attempt.exception() from e
            # This should never be reached, but satisfies type checker
            raise RuntimeError("Retry logic failed unexpectedly")
        return wrapper
    return decorator


def with_circuit_breaker(circuit: CircuitBreaker) -> Callable:
    """
    Decorator for async functions with circuit breaker.

    Args:
        circuit: CircuitBreaker instance to use

    Returns:
        Decorated function with circuit breaker logic
    """
    def decorator(func: Callable[..., T]) -> Callable[..., T]:
        @wraps(func)
        async def wrapper(*args: Any, **kwargs: Any) -> T:
            if not await circuit.can_execute():
                raise CircuitOpenError(
                    f"Circuit breaker '{circuit.name}' is open. Service unavailable."
                )

            try:
                result = await func(*args, **kwargs)
                await circuit.record_success()
                return result
            except Exception as e:
                await circuit.record_failure()
                raise
        return wrapper
    return decorator


# Global circuit breakers for different services
_circuit_breakers: dict[str, CircuitBreaker] = {}


def get_circuit_breaker(name: str, config: CircuitBreakerConfig | None = None) -> CircuitBreaker:
    """Get or create a circuit breaker by name."""
    if name not in _circuit_breakers:
        _circuit_breakers[name] = CircuitBreaker(name, config)
    return _circuit_breakers[name]


def reset_circuit_breaker(name: str) -> None:
    """Reset a circuit breaker (for testing)."""
    if name in _circuit_breakers:
        del _circuit_breakers[name]
