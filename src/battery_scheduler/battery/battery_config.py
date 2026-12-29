"""All battery thresholds and rates live here (values are percentage points)."""
from __future__ import annotations

import math
from dataclasses import dataclass, fields
from typing import Any


@dataclass(frozen=True)
class BatteryConfig:
    initial_level: float = 100.0
    low_threshold: float = 25.0
    critical_threshold: float = 10.0
    resume_threshold: float = 80.0
    movement_drain_per_minute: float = 0.5
    idle_drain_per_minute: float = 0.08
    charging_rate_per_minute: float = 1.0
    history_limit: int = 5000

    def __post_init__(self) -> None:
        for item in fields(self):
            if not math.isfinite(getattr(self, item.name)):
                raise ValueError(f"{item.name} must be a finite number")
        if not 0 <= self.initial_level <= 100:
            raise ValueError("initial_level must be between 0 and 100")
        if not 0 <= self.critical_threshold < self.low_threshold < self.resume_threshold <= 100:
            raise ValueError("Thresholds must satisfy 0 <= critical < low < resume <= 100")
        if self.movement_drain_per_minute < 0 or self.idle_drain_per_minute < 0:
            raise ValueError("Drain rates cannot be negative")
        if self.charging_rate_per_minute <= 0:
            raise ValueError("charging_rate_per_minute must be positive")
        if self.history_limit < 1:
            raise ValueError("history_limit must be at least 1")

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "BatteryConfig":
        return cls(**data)  # unknown keys raise TypeError, so typos are noticed
