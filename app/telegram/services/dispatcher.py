"""PromoDispatcher — automated background dispatch of due Telegram posts.

Story-005: turns the manual ``send-due`` invocation into a loop that
periodically dispatches whatever is due. The loop is bounded and its sleep
function is injectable so tests stay deterministic and offline.
"""

from __future__ import annotations

import time
from collections.abc import Callable

from loguru import logger

from app.telegram.services.scheduler import PromoScheduler


class PromoDispatcher:
    """Run the due-post dispatch loop for the Promo Scheduler.

    Each tick calls :meth:`PromoScheduler.dispatch_due` and then sleeps for
    ``interval_seconds``. A failing tick is logged and the loop continues,
    so a single send failure never takes the scheduler down.
    """

    def __init__(
        self,
        scheduler: PromoScheduler,
        interval_seconds: float = 60.0,
        sleep_fn: Callable[[float], None] = time.sleep,
    ) -> None:
        if interval_seconds < 0:
            raise ValueError("interval_seconds must be >= 0")
        self._scheduler = scheduler
        self._interval_seconds = interval_seconds
        self._sleep_fn = sleep_fn

    @property
    def interval_seconds(self) -> float:
        """Return the configured time between dispatch ticks."""
        return self._interval_seconds

    def run(self, max_iterations: int | None = None) -> int:
        """Dispatch due posts repeatedly until stopped.

        Args:
            max_iterations: Number of dispatch ticks before returning.
                ``None`` runs until interrupted (e.g. ``KeyboardInterrupt``).

        Returns:
            The number of dispatch ticks performed.
        """
        iterations = 0
        while max_iterations is None or iterations < max_iterations:
            try:
                dispatched = self._scheduler.dispatch_due()
            except Exception as exc:  # noqa: BLE001 - keep the loop alive
                logger.error("Promo dispatch tick {} failed: {}", iterations + 1, exc)
            else:
                logger.info(
                    "Promo dispatch tick {} sent {} due post(s)",
                    iterations + 1, len(dispatched),
                )
            iterations += 1
            if max_iterations is None or iterations < max_iterations:
                self._sleep_fn(self._interval_seconds)
        return iterations
