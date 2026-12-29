"""Enumerations used by the scheduler."""
from enum import Enum, IntEnum


class TaskStatus(str, Enum):
    PENDING = "PENDING"
    DONE = "DONE"
    SNOOZED = "SNOOZED"
    MISSED = "MISSED"


class TaskCategory(str, Enum):
    MEDICINE = "MEDICINE"
    MEAL = "MEAL"
    EXERCISE = "EXERCISE"
    ROUTINE = "ROUTINE"

    @property
    def essential(self) -> bool:
        """Essential reminders still fire while the robot is docking or charging."""
        return self in (TaskCategory.MEDICINE, TaskCategory.MEAL)


class TaskPriority(IntEnum):
    LOW = 1
    MEDIUM = 2
    HIGH = 3


class Recurrence(str, Enum):
    NONE = "NONE"
    DAILY = "DAILY"


class Role(str, Enum):
    ELDERLY_USER = "ELDERLY_USER"
    CAREGIVER = "CAREGIVER"
    SYSTEM = "SYSTEM"  # can never confirm a task
