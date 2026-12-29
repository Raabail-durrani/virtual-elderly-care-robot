"""The single entry point the other team members use."""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from datetime import datetime, time, timedelta
from pathlib import Path
from typing import Any

from battery.battery_config import BatteryConfig
from battery.battery_manager import BatteryManager, RobotActivity
from core.clock import Clock, SystemClock
from core.events import Event, EventBus, EventType
from docking.docking_controller import DockingConfig, DockingController
from integration.interfaces import MockNavigator, NavigationInterface
from scheduler.task import Actor, Task
from scheduler.task_scheduler import SchedulerConfig, TaskScheduler
from scheduler.task_status import Recurrence, TaskCategory, TaskPriority
from state_machine.robot_states import RobotState, RobotStateMachine


@dataclass(frozen=True)
class SystemConfig:
    battery: BatteryConfig = field(default_factory=BatteryConfig)
    docking: DockingConfig = field(default_factory=DockingConfig)
    scheduler: SchedulerConfig = field(default_factory=SchedulerConfig)

    @classmethod
    def load(cls, path: str | Path) -> "SystemConfig":
        data = json.loads(Path(path).read_text(encoding="utf-8"))
        unknown = set(data) - {"battery", "docking", "scheduler"}
        if unknown:
            raise ValueError(f"Unknown config sections: {sorted(unknown)}")
        return cls(BatteryConfig.from_dict(data.get("battery", {})),
                   DockingConfig(**data.get("docking", {})),
                   SchedulerConfig(**data.get("scheduler", {})))


class RobotSystem:
    def __init__(self, config: SystemConfig | None = None, clock: Clock | None = None,
                 navigator: NavigationInterface | None = None) -> None:
        config = config or SystemConfig()
        self.clock = clock or SystemClock()
        self.events = EventBus(self.clock)
        self.battery = BatteryManager(config.battery, self.clock, self.events)
        self.machine = RobotStateMachine(self.clock, self.events)
        self.docking = DockingController(config.docking, self.battery, self.machine,
                                         navigator or MockNavigator(), self.clock, self.events)
        self.scheduler = TaskScheduler(config.scheduler, self.clock, self.events)
        self.activity = RobotActivity.IDLE
        self._last_tick = self.clock.now()
        self.events.subscribe(self._on_event)

    def _on_event(self, event: Event) -> None:
        """Glue: the state machine and the scheduler never call each other directly."""
        if event.type != EventType.STATE_CHANGED:
            return
        if event.data["source"] == RobotState.NORMAL.value:
            self.scheduler.pause_non_essential()
            self.events.publish(EventType.ACTIVITIES_PAUSED, "Non-essential activities paused")
        elif event.data["target"] == RobotState.NORMAL.value:
            self.scheduler.resume_non_essential()
            self.events.publish(EventType.ACTIVITIES_RESUMED, "Non-essential activities resumed")

    # ---- main loop -------------------------------------------------------
    def tick(self) -> None:
        """Call regularly. Applies the time elapsed since the previous call."""
        now = self.clock.now()
        minutes = max(0.0, (now - self._last_tick).total_seconds() / 60)
        self._last_tick = now
        state = self.machine.state
        if state == RobotState.CHARGING:
            self.battery.charge_battery(minutes)
        elif state == RobotState.RETURNING_TO_DOCK:
            self.battery.consume_battery(minutes, RobotActivity.MOVING)
        elif state == RobotState.NORMAL:
            self.battery.consume_battery(minutes, self.activity)
        else:
            self.battery.consume_battery(minutes, RobotActivity.IDLE)
        self.docking.update()
        self.scheduler.update()

    # ---- Person 1 --------------------------------------------------------
    def set_activity(self, activity: RobotActivity) -> None:
        self.activity = activity

    # ---- Person 2 --------------------------------------------------------
    def request_docking(self, reason: str = "manual request") -> bool:
        return self.docking.request_docking(reason)

    def notify_docking_arrival(self, request_id: str) -> bool:
        return self.docking.notify_arrival(request_id)

    def notify_docking_failure(self, request_id: str, reason: str) -> bool:
        return self.docking.notify_failure(request_id, reason)

    # ---- Persons 4 and 5 -------------------------------------------------
    def get_battery_status(self) -> dict[str, Any]:
        return self.battery.get_battery_status()

    def get_robot_state(self) -> str:
        return self.machine.state.value

    def get_pending_tasks(self) -> list[dict[str, Any]]:
        return [t.to_dict() for t in self.scheduler.get_pending_tasks()]

    def get_task_history(self) -> list[dict[str, Any]]:
        return [h.to_dict() for h in self.scheduler.get_task_history()]

    def get_system_events(self, after_sequence: int = 0) -> list[dict[str, Any]]:
        return [e.to_dict() for e in self.events.get_events(after_sequence=after_sequence)]

    def get_dashboard_snapshot(self) -> dict[str, Any]:
        return {"robot_state": self.get_robot_state(), "battery": self.get_battery_status(),
                "tasks": [t.to_dict() for t in self.scheduler.get_all_tasks()],
                "history": self.get_task_history()}

    def add_task(self, name: str, scheduled_at: datetime, **options: Any) -> Task:
        return self.scheduler.add_task(name, scheduled_at, **options)

    def mark_task_done(self, task_id: str, actor: Actor) -> Task:
        return self.scheduler.mark_task_done(task_id, actor)

    def snooze_task(self, task_id: str, actor: Actor, minutes: int | None = None) -> Task:
        return self.scheduler.snooze_task(task_id, actor, minutes)

    def load_daily_tasks(self, path: str | Path) -> list[Task]:
        """Load daily routines from JSON; each gets its next time from now."""
        items = json.loads(Path(path).read_text(encoding="utf-8"))
        now = self.clock.now()
        loaded = []
        for item in items:
            when = datetime.combine(now.date(), time.fromisoformat(item["time"]), now.tzinfo)
            if when < now:
                when += timedelta(days=1)
            loaded.append(self.add_task(
                item["name"], when, description=item.get("description", ""),
                category=TaskCategory(item.get("category", "ROUTINE")),
                priority=TaskPriority[item.get("priority", "MEDIUM")],
                snooze_minutes=item.get("snooze_minutes"),
                recurrence=Recurrence(item.get("recurrence", "DAILY"))))
        return loaded
