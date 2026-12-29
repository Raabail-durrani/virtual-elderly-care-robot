"""Simulated battery: drain, charge, threshold detection and history."""
from __future__ import annotations

import math
from collections import deque
from dataclasses import asdict, dataclass
from datetime import datetime
from enum import Enum
from typing import Any

from battery.battery_config import BatteryConfig
from core.clock import Clock
from core.events import EventBus, EventType, Severity


class RobotActivity(str, Enum):
    IDLE = "IDLE"
    MOVING = "MOVING"


class BatteryStatus(str, Enum):
    FULL = "FULL"
    NORMAL = "NORMAL"
    LOW = "LOW"
    CRITICAL = "CRITICAL"
    DEPLETED = "DEPLETED"


@dataclass(frozen=True)
class BatteryRecord:
    timestamp: datetime
    action: str
    minutes: float
    level_before: float
    level_after: float

    def to_dict(self) -> dict[str, Any]:
        data = asdict(self)
        data["timestamp"] = self.timestamp.isoformat()
        return data


class BatteryManager:
    def __init__(self, config: BatteryConfig, clock: Clock, events: EventBus) -> None:
        self.config = config
        self._clock = clock
        self._events = events
        self._level = float(config.initial_level)
        self._history: deque[BatteryRecord] = deque(maxlen=config.history_limit)
        self._reported: set[EventType] = set()
        if self._level >= 100:
            self._reported.add(EventType.BATTERY_FULL)  # starting full is not news
        self._publish_threshold_events()

    # ---- queries ---------------------------------------------------------
    def get_battery_level(self) -> float:
        return self._level

    def is_low_battery(self) -> bool:
        return self._level <= self.config.low_threshold

    def is_critical_battery(self) -> bool:
        return self._level <= self.config.critical_threshold

    def is_depleted(self) -> bool:
        return self._level <= 0

    def status(self) -> BatteryStatus:
        if self.is_depleted():
            return BatteryStatus.DEPLETED
        if self.is_critical_battery():
            return BatteryStatus.CRITICAL
        if self.is_low_battery():
            return BatteryStatus.LOW
        return BatteryStatus.FULL if self._level >= 100 else BatteryStatus.NORMAL

    def get_battery_status(self) -> dict[str, Any]:
        return {
            "level": round(self._level, 2),
            "status": self.status().value,
            "is_low": self.is_low_battery(),
            "is_critical": self.is_critical_battery(),
            "timestamp": self._clock.now().isoformat(),
        }

    def get_battery_history(self) -> list[BatteryRecord]:
        return list(self._history)

    # ---- changes ---------------------------------------------------------
    def consume_battery(self, minutes: float,
                        activity: RobotActivity = RobotActivity.IDLE) -> float:
        """Drain the battery for `minutes`; return the amount actually used."""
        self._check_minutes(minutes)
        rate = (self.config.movement_drain_per_minute if activity == RobotActivity.MOVING
                else self.config.idle_drain_per_minute)
        return -self._apply(-rate * minutes, activity.value, minutes)

    def charge_battery(self, minutes: float) -> float:
        """Charge for `minutes`; return the amount actually gained."""
        self._check_minutes(minutes)
        return self._apply(self.config.charging_rate_per_minute * minutes, "CHARGING", minutes)

    # ---- internals -------------------------------------------------------
    @staticmethod
    def _check_minutes(minutes: float) -> None:
        if not math.isfinite(minutes) or minutes < 0:
            raise ValueError("minutes must be a finite number >= 0")

    def _apply(self, delta: float, action: str, minutes: float) -> float:
        before = self._level
        # rounding stops float noise from hiding an exact threshold crossing
        self._level = round(min(100.0, max(0.0, before + delta)), 6)
        if minutes > 0:
            self._history.append(BatteryRecord(self._clock.now(), action, minutes,
                                               before, self._level))
        self._publish_threshold_events()
        return self._level - before

    def _publish_threshold_events(self) -> None:
        """Publish each condition once, and re-arm it when the condition clears."""
        checks = (
            (EventType.LOW_BATTERY, self.is_low_battery(), Severity.WARNING, "Battery low"),
            (EventType.CRITICAL_BATTERY, self.is_critical_battery(), Severity.CRITICAL,
             "Battery critical"),
            (EventType.BATTERY_DEPLETED, self.is_depleted(), Severity.CRITICAL,
             "Battery empty"),
            (EventType.BATTERY_FULL, self._level >= 100, Severity.INFO, "Battery full"),
        )
        for event_type, active, severity, text in checks:
            if not active:
                self._reported.discard(event_type)
            elif event_type not in self._reported:
                self._reported.add(event_type)
                self._events.publish(event_type, f"{text} ({self._level:.1f}%)",
                                     severity, level=round(self._level, 2))
