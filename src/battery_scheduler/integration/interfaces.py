"""Contracts between Person 3 and the rest of the team, plus mocks."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Protocol

from core.events import Event, EventType


@dataclass(frozen=True)
class DockingRequest:
    request_id: str
    requested_at: datetime
    battery_level: float
    urgent: bool
    attempt: int


class NavigationInterface(Protocol):
    """Implemented by Person 2.

    Return True if the request is accepted. Report the outcome later through
    RobotSystem.notify_docking_arrival(request_id) or
    RobotSystem.notify_docking_failure(request_id, reason).
    """

    def request_docking(self, request: DockingRequest) -> bool: ...


class MockNavigator:
    """Stand-in for Person 2. It records requests; it does not plan any path."""

    def __init__(self, accept: bool = True) -> None:
        self.accept = accept
        self.requests: list[DockingRequest] = []

    def request_docking(self, request: DockingRequest) -> bool:
        self.requests.append(request)
        return self.accept


class MockMonitoring:
    """Stand-in for Person 4: collects alerts, performs no escalation.

    Usage: system.events.subscribe(monitoring.handle_event)
    """

    WATCHED = {EventType.CRITICAL_BATTERY, EventType.BATTERY_DEPLETED,
               EventType.TASK_MISSED, EventType.DOCKING_UNAVAILABLE}

    def __init__(self) -> None:
        self.alerts: list[Event] = []

    def handle_event(self, event: Event) -> None:
        if event.type in self.WATCHED:
            self.alerts.append(event)
