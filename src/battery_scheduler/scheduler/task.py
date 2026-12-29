"""Data objects for tasks."""
from __future__ import annotations

from dataclasses import asdict, dataclass
from datetime import datetime
from enum import Enum
from typing import Any

from scheduler.task_status import Recurrence, Role, TaskCategory, TaskPriority, TaskStatus


def _plain(value: Any) -> Any:
    if isinstance(value, datetime):
        return value.isoformat()
    if isinstance(value, TaskPriority):
        return value.name
    if isinstance(value, Enum):
        return value.value
    return value


@dataclass(frozen=True)
class Actor:
    """Who is confirming or changing a task."""

    name: str
    role: Role


@dataclass
class Task:
    task_id: str
    series_id: str
    name: str
    description: str
    scheduled_at: datetime
    category: TaskCategory
    priority: TaskPriority
    snooze_minutes: int
    created_at: datetime
    recurrence: Recurrence = Recurrence.NONE
    status: TaskStatus = TaskStatus.PENDING
    snoozed_until: datetime | None = None
    reminded_at: datetime | None = None
    miss_deadline: datetime | None = None
    deferred: bool = False
    snooze_count: int = 0
    resolved_at: datetime | None = None
    completed_by: str | None = None

    @property
    def due_at(self) -> datetime:
        """When the next reminder is due (the snooze time wins if set)."""
        return self.snoozed_until or self.scheduled_at

    @property
    def is_open(self) -> bool:
        return self.status in (TaskStatus.PENDING, TaskStatus.SNOOZED)

    def to_dict(self) -> dict[str, Any]:
        return {key: _plain(value) for key, value in asdict(self).items()}


@dataclass(frozen=True)
class TaskHistoryEntry:
    timestamp: datetime
    task_id: str
    name: str
    action: str
    status: TaskStatus
    actor: str

    def to_dict(self) -> dict[str, Any]:
        return {key: _plain(value) for key, value in asdict(self).items()}
