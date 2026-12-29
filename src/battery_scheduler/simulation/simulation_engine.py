"""Accelerated simulation: advances a fake clock and plays the other actors."""
from __future__ import annotations

import logging
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from typing import Callable

from battery.battery_manager import RobotActivity
from core.clock import SimulatedClock
from integration.interfaces import DockingRequest
from integration.robot_system import RobotSystem, SystemConfig
from scheduler.task import Actor
from scheduler.task_scheduler import SchedulerError
from scheduler.task_status import Role

logger = logging.getLogger("person3.simulation")


class SimulatedNavigator:
    """Pretends to drive to the dock: just waits `travel` time, then reports."""

    def __init__(self, travel: timedelta = timedelta(minutes=4), failures: int = 0) -> None:
        self.travel = travel
        self.failures_left = failures
        self._request: DockingRequest | None = None

    def request_docking(self, request: DockingRequest) -> bool:
        self._request = request
        return True

    def step(self, system: RobotSystem) -> None:
        request = self._request
        if request and system.clock.now() >= request.requested_at + self.travel:
            self._request = None
            if self.failures_left > 0:
                self.failures_left -= 1
                system.notify_docking_failure(request.request_id, "path blocked (simulated)")
            else:
                system.notify_docking_arrival(request.request_id)


@dataclass(frozen=True)
class Response:
    """How the simulated person reacts to one reminder."""

    action: str  # "done", "snooze" or "ignore"
    after_minutes: int = 2


@dataclass
class SimulationEngine:
    start: datetime
    config: SystemConfig = field(default_factory=SystemConfig)
    tick_length: timedelta = timedelta(minutes=1)
    navigator: SimulatedNavigator = field(default_factory=SimulatedNavigator)
    # task name -> responses used in order for each reminder of that task
    responses: dict[str, list[Response]] = field(default_factory=dict)
    movement_minutes_per_hour: int = 20

    def __post_init__(self) -> None:
        if self.tick_length <= timedelta(0):
            raise ValueError("tick_length must be positive")
        self.clock = SimulatedClock(self.start)
        self.system = RobotSystem(self.config, self.clock, self.navigator)
        self._waiting: list[tuple[datetime, str, str]] = []
        self._last_sequence = 0
        self.user = Actor("Mrs. Khan", Role.ELDERLY_USER)

    def step(self) -> None:
        self.clock.advance(self.tick_length)
        elapsed = self.clock.now() - self.start
        moving = (elapsed.total_seconds() // 60) % 60 < self.movement_minutes_per_hour
        self.system.set_activity(RobotActivity.MOVING if moving else RobotActivity.IDLE)
        self.navigator.step(self.system)
        self.system.tick()
        self._queue_responses()
        self._apply_responses()

    def _queue_responses(self) -> None:
        for event in self.system.events.get_events(after_sequence=self._last_sequence):
            self._last_sequence = event.sequence
            if event.type.value != "TASK_REMINDER":
                continue
            script = self.responses.get(event.data["name"])
            if script:
                reply = script.pop(0)
                if reply.action != "ignore":
                    due = self.clock.now() + timedelta(minutes=reply.after_minutes)
                    self._waiting.append((due, event.data["task_id"], reply.action))

    def _apply_responses(self) -> None:
        now = self.clock.now()
        ready = [w for w in self._waiting if w[0] <= now]
        self._waiting = [w for w in self._waiting if w[0] > now]
        for _, task_id, action in ready:
            try:
                if action == "done":
                    self.system.mark_task_done(task_id, self.user)
                else:
                    self.system.snooze_task(task_id, self.user)
            except SchedulerError as error:  # e.g. replied after the deadline
                logger.warning("Reply '%s' for %s rejected: %s", action, task_id, error)

    def run_until(self, end: datetime,
                  on_step: Callable[["SimulationEngine"], None] | None = None) -> None:
        while self.clock.now() < end:
            self.step()
            if on_step:
                on_step(self)
