"""Medicine and daily routine scheduler. Knows nothing about the battery."""
from __future__ import annotations

from dataclasses import dataclass, replace
from datetime import datetime, timedelta

from core.clock import Clock
from core.events import EventBus, EventType, Severity
from scheduler.task import Actor, Task, TaskHistoryEntry
from scheduler.task_status import Recurrence, Role, TaskCategory, TaskPriority, TaskStatus


@dataclass(frozen=True)
class SchedulerConfig:
    default_snooze_minutes: int = 10
    max_snooze_minutes: int = 120
    max_snoozes: int = 3
    miss_window_minutes: int = 30
    early_confirm_minutes: int = 60
    max_deferral_minutes: int = 180

    def __post_init__(self) -> None:
        if not 0 < self.default_snooze_minutes <= self.max_snooze_minutes:
            raise ValueError("default_snooze_minutes must be in (0, max_snooze_minutes]")
        if self.miss_window_minutes <= 0 or self.max_snoozes < 0:
            raise ValueError("miss_window_minutes must be > 0 and max_snoozes >= 0")
        if self.early_confirm_minutes < 0 or self.max_deferral_minutes < self.miss_window_minutes:
            raise ValueError("Invalid early_confirm_minutes or max_deferral_minutes")


class SchedulerError(Exception):
    pass


class TaskNotFoundError(SchedulerError):
    pass


class DuplicateTaskError(SchedulerError):
    pass


class InvalidTaskOperation(SchedulerError):
    pass


class UnauthorizedError(SchedulerError):
    pass


AUTHORIZED_ROLES = frozenset({Role.ELDERLY_USER, Role.CAREGIVER})
EDITABLE_FIELDS = frozenset({"name", "description", "scheduled_at", "category",
                             "priority", "snooze_minutes", "recurrence"})


class TaskScheduler:
    def __init__(self, config: SchedulerConfig, clock: Clock, events: EventBus) -> None:
        self.config = config
        self._clock = clock
        self._events = events
        self._tasks: dict[str, Task] = {}
        self._history: list[TaskHistoryEntry] = []
        self._counter = 0
        self._paused = False

    # ---- create / update / delete ---------------------------------------
    def add_task(self, name: str, scheduled_at: datetime, *, description: str = "",
                 category: TaskCategory = TaskCategory.ROUTINE,
                 priority: TaskPriority = TaskPriority.MEDIUM,
                 snooze_minutes: int | None = None,
                 recurrence: Recurrence = Recurrence.NONE) -> Task:
        name = name.strip()
        snooze = self.config.default_snooze_minutes if snooze_minutes is None else snooze_minutes
        self._validate(name, scheduled_at, snooze)
        self._check_duplicate(name, scheduled_at)
        task_id = self._next_id()
        task = Task(task_id, task_id, name, description, scheduled_at, category, priority,
                    snooze, self._clock.now(), recurrence)
        self._tasks[task_id] = task
        self._record(task, "ADDED", "system")
        self._publish(EventType.TASK_ADDED, task, f"Task added: {name}")
        return replace(task)

    def update_task(self, task_id: str, **changes: object) -> Task:
        task = self._open_task(task_id)
        unknown = set(changes) - EDITABLE_FIELDS
        if unknown:
            raise InvalidTaskOperation(f"Cannot edit: {', '.join(sorted(unknown))}")
        updated = replace(task, **changes)
        updated.name = updated.name.strip()
        self._validate(updated.name, updated.scheduled_at, updated.snooze_minutes)
        self._check_duplicate(updated.name, updated.scheduled_at, ignore=task_id)
        if "scheduled_at" in changes:  # a new time starts a fresh reminder cycle
            updated = replace(updated, status=TaskStatus.PENDING, snoozed_until=None,
                              reminded_at=None, miss_deadline=None, deferred=False,
                              snooze_count=0)
        self._tasks[task_id] = updated
        self._record(updated, "UPDATED", "system")
        self._publish(EventType.TASK_UPDATED, updated, f"Task updated: {updated.name}")
        return replace(updated)

    def delete_task(self, task_id: str) -> None:
        """Remove a task. Deleting the open occurrence of a daily task ends the series."""
        task = self._get(task_id)
        del self._tasks[task_id]
        self._record(task, "DELETED", "system")
        self._publish(EventType.TASK_DELETED, task, f"Task deleted: {task.name}")

    # ---- user actions ----------------------------------------------------
    def mark_task_done(self, task_id: str, actor: Actor) -> Task:
        self._authorize(actor)
        self._expire_if_overdue(task_id)
        task = self._open_task(task_id)
        earliest = task.scheduled_at - timedelta(minutes=self.config.early_confirm_minutes)
        if self._clock.now() < earliest:
            raise InvalidTaskOperation(f"Too early to confirm '{task.name}'")
        task.status = TaskStatus.DONE
        task.resolved_at = self._clock.now()
        task.completed_by = actor.name
        self._record(task, "DONE", actor.name)
        self._publish(EventType.TASK_DONE, task, f"{task.name} confirmed done by {actor.name}")
        self._schedule_next(task)
        return replace(task)

    def snooze_task(self, task_id: str, actor: Actor, minutes: int | None = None) -> Task:
        self._authorize(actor)
        self._expire_if_overdue(task_id)
        task = self._open_task(task_id)
        if task.reminded_at is None:
            raise InvalidTaskOperation("Only a task with an active reminder can be snoozed")
        if task.snooze_count >= self.config.max_snoozes:
            raise InvalidTaskOperation(f"Snooze limit reached for '{task.name}'")
        minutes = task.snooze_minutes if minutes is None else minutes
        if not 0 < minutes <= self.config.max_snooze_minutes:
            raise InvalidTaskOperation(
                f"Snooze must be 1-{self.config.max_snooze_minutes} minutes")
        task.status = TaskStatus.SNOOZED
        task.snoozed_until = self._clock.now() + timedelta(minutes=minutes)
        task.reminded_at = task.miss_deadline = None
        task.deferred = False
        task.snooze_count += 1
        self._record(task, "SNOOZED", actor.name)
        self._publish(EventType.TASK_SNOOZED, task,
                      f"{task.name} snoozed until {task.snoozed_until:%H:%M}")
        return replace(task)

    # ---- timing ----------------------------------------------------------
    def update(self) -> list[Task]:
        """Fire due reminders and detect missed tasks. Returns tasks just reminded."""
        reminded: list[Task] = []
        # loop again when a missed daily task creates an occurrence already in the past
        seen: set[str] = set()
        while pending := [t for t in self._tasks.values()
                          if t.is_open and t.task_id not in seen]:
            for task in sorted(pending, key=lambda t: (t.due_at, -t.priority)):
                seen.add(task.task_id)
                if self._process(task):
                    reminded.append(replace(task))
        return reminded

    def _process(self, task: Task) -> bool:
        now = self._clock.now()
        if task.reminded_at is not None:
            if task.miss_deadline and now >= task.miss_deadline:
                self._mark_missed(task)
            return False
        if now < task.due_at:
            return False
        window = timedelta(minutes=self.config.miss_window_minutes)
        if task.deferred or (self._paused and not task.category.essential):
            if now >= task.due_at + timedelta(minutes=self.config.max_deferral_minutes):
                self._mark_missed(task)
                return False
            if self._paused:
                task.deferred = True
                return False
        elif now >= task.due_at + window:
            self._mark_missed(task)  # far too late: never prompt a late dose
            return False
        task.reminded_at = now
        # an on-time reminder counts from the due time; a deferred one from now
        task.miss_deadline = (now if task.deferred else task.due_at) + window
        task.status = TaskStatus.PENDING
        self._record(task, "REMINDED", "system")
        self._publish(EventType.TASK_REMINDER, task,
                      f"REMINDER [{task.priority.name}] {task.name}: {task.description}")
        return True

    def pause_non_essential(self) -> None:
        self._paused = True

    def resume_non_essential(self) -> None:
        self._paused = False

    # ---- queries (copies, so callers cannot bypass the rules) ------------
    def get_task(self, task_id: str) -> Task:
        return replace(self._get(task_id))

    def get_all_tasks(self) -> list[Task]:
        return [replace(t) for t in sorted(self._tasks.values(), key=lambda t: t.scheduled_at)]

    def get_pending_tasks(self) -> list[Task]:
        return [t for t in self.get_all_tasks() if t.status == TaskStatus.PENDING]

    def get_active_reminders(self) -> list[Task]:
        return [t for t in self.get_all_tasks() if t.is_open and t.reminded_at is not None]

    def get_upcoming_tasks(self, within: timedelta = timedelta(hours=24)) -> list[Task]:
        now = self._clock.now()
        found = [t for t in self.get_all_tasks() if t.is_open and now < t.due_at <= now + within]
        return sorted(found, key=lambda t: t.due_at)

    def get_task_history(self, task_id: str | None = None) -> list[TaskHistoryEntry]:
        return [h for h in self._history if task_id is None or h.task_id == task_id]

    # ---- internals -------------------------------------------------------
    def _next_id(self) -> str:
        self._counter += 1
        return f"TASK-{self._counter:04d}"

    def _get(self, task_id: str) -> Task:
        try:
            return self._tasks[task_id]
        except KeyError:
            raise TaskNotFoundError(f"No task with id {task_id}") from None

    def _open_task(self, task_id: str) -> Task:
        task = self._get(task_id)
        if not task.is_open:
            raise InvalidTaskOperation(f"'{task.name}' is already {task.status.value}")
        return task

    def _expire_if_overdue(self, task_id: str) -> None:
        """A late reply must not beat the deadline just because no tick ran yet."""
        task = self._get(task_id)
        if task.is_open and task.miss_deadline and self._clock.now() >= task.miss_deadline:
            self._mark_missed(task)

    def _authorize(self, actor: Actor) -> None:
        if actor.role not in AUTHORIZED_ROLES or not actor.name.strip():
            raise UnauthorizedError("Only a named user or caregiver may do this")

    def _validate(self, name: str, scheduled_at: datetime, snooze: int) -> None:
        if not name:
            raise InvalidTaskOperation("Task name cannot be empty")
        if (scheduled_at.tzinfo is None) != (self._clock.now().tzinfo is None):
            raise InvalidTaskOperation("scheduled_at and clock must use the same timezone style")
        if not 0 < snooze <= self.config.max_snooze_minutes:
            raise InvalidTaskOperation("Invalid snooze duration")

    def _is_duplicate(self, name: str, when: datetime, ignore: str | None = None) -> bool:
        return any(t.task_id != ignore and t.name.casefold() == name.casefold()
                   and t.scheduled_at == when for t in self._tasks.values())

    def _check_duplicate(self, name: str, when: datetime, ignore: str | None = None) -> None:
        if self._is_duplicate(name, when, ignore):
            raise DuplicateTaskError(f"'{name}' is already scheduled at {when}")

    def _mark_missed(self, task: Task) -> None:
        task.status = TaskStatus.MISSED
        task.resolved_at = self._clock.now()
        self._record(task, "MISSED", "system")
        self._publish(EventType.TASK_MISSED, task, f"MISSED: {task.name}", Severity.WARNING)
        self._schedule_next(task)

    def _schedule_next(self, task: Task) -> None:
        if task.recurrence != Recurrence.DAILY:
            return
        when = task.scheduled_at + timedelta(days=1)
        if self._is_duplicate(task.name, when):
            return
        new_id = self._next_id()
        self._tasks[new_id] = Task(new_id, task.series_id, task.name, task.description, when,
                                   task.category, task.priority, task.snooze_minutes,
                                   self._clock.now(), task.recurrence)
        self._record(self._tasks[new_id], "ADDED", "system")

    def _record(self, task: Task, action: str, actor: str) -> None:
        self._history.append(TaskHistoryEntry(self._clock.now(), task.task_id, task.name,
                                              action, task.status, actor))

    def _publish(self, event_type: EventType, task: Task, message: str,
                 severity: Severity = Severity.INFO) -> None:
        self._events.publish(event_type, message, severity, task_id=task.task_id,
                             name=task.name, category=task.category.value,
                             priority=task.priority.name)
