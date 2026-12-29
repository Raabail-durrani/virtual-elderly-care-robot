"""Structured events shared by all parts of the module."""
from __future__ import annotations

import json
import logging
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import Any, Callable

from core.clock import Clock

logger = logging.getLogger("person3.events")


class Severity(str, Enum):
    INFO = "INFO"
    WARNING = "WARNING"
    CRITICAL = "CRITICAL"


class EventType(str, Enum):
    LOW_BATTERY = "LOW_BATTERY"
    CRITICAL_BATTERY = "CRITICAL_BATTERY"
    BATTERY_DEPLETED = "BATTERY_DEPLETED"
    BATTERY_FULL = "BATTERY_FULL"

    STATE_CHANGED = "STATE_CHANGED"

    DOCKING_REQUESTED = "DOCKING_REQUESTED"
    DOCKING_ARRIVED = "DOCKING_ARRIVED"
    DOCKING_FAILED = "DOCKING_FAILED"
    DOCKING_URGENT = "DOCKING_URGENT"
    DOCKING_UNAVAILABLE = "DOCKING_UNAVAILABLE"
    CHARGING_STARTED = "CHARGING_STARTED"
    CHARGING_INTERRUPTED = "CHARGING_INTERRUPTED"
    CHARGING_COMPLETED = "CHARGING_COMPLETED"
    ACTIVITIES_PAUSED = "ACTIVITIES_PAUSED"
    ACTIVITIES_RESUMED = "ACTIVITIES_RESUMED"

    TASK_ADDED = "TASK_ADDED"
    TASK_UPDATED = "TASK_UPDATED"
    TASK_DELETED = "TASK_DELETED"
    TASK_REMINDER = "TASK_REMINDER"
    TASK_DONE = "TASK_DONE"
    TASK_SNOOZED = "TASK_SNOOZED"
    TASK_MISSED = "TASK_MISSED"


@dataclass(frozen=True)
class Event:
    sequence: int
    timestamp: datetime
    type: EventType
    severity: Severity
    message: str
    data: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {
            "sequence": self.sequence,
            "timestamp": self.timestamp.isoformat(),
            "type": self.type.value,
            "severity": self.severity.value,
            "message": self.message,
            "data": dict(self.data),
        }


Subscriber = Callable[[Event], None]


class EventBus:
    """Records every event and forwards it to subscribers."""

    def __init__(self, clock: Clock) -> None:
        self._clock = clock
        self._events: list[Event] = []
        self._subscribers: list[Subscriber] = []

    def subscribe(self, callback: Subscriber) -> None:
        self._subscribers.append(callback)

    def publish(self, event_type: EventType, message: str,
                severity: Severity = Severity.INFO, **data: Any) -> Event:
        event = Event(len(self._events) + 1, self._clock.now(), event_type,
                      severity, message, data)
        self._events.append(event)
        logger.info("%s | %s | %s", event.timestamp.isoformat(), event_type.value, message)
        for callback in list(self._subscribers):
            try:
                callback(event)
            except Exception:  # another member's bug must not stop the robot
                logger.exception("Subscriber failed while handling %s", event_type.value)
        return event

    def get_events(self, event_type: EventType | None = None,
                   after_sequence: int = 0) -> list[Event]:
        return [e for e in self._events
                if e.sequence > after_sequence and (event_type is None or e.type == event_type)]

    def export_json(self) -> str:
        return json.dumps([e.to_dict() for e in self._events], indent=2)
