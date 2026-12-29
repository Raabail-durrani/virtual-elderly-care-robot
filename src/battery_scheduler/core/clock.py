"""Injectable clocks, so that time can be controlled in demos and tests."""
from __future__ import annotations

from datetime import datetime, timedelta
from typing import Protocol


class Clock(Protocol):
    """Anything that can tell the current time."""

    def now(self) -> datetime: ...


class SystemClock:
    """Real wall-clock time (for a future live deployment)."""

    def now(self) -> datetime:
        return datetime.now()


class SimulatedClock:
    """A clock that only moves when told to."""

    def __init__(self, start: datetime) -> None:
        self._now = start

    def now(self) -> datetime:
        return self._now

    def advance(self, delta: timedelta) -> datetime:
        if delta < timedelta(0):
            raise ValueError("Simulated time cannot move backwards")
        self._now += delta
        return self._now
