"""Finite state machine for the robot's power/docking behaviour."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from enum import Enum

from core.clock import Clock
from core.events import EventBus, EventType


class RobotState(str, Enum):
    NORMAL = "NORMAL"                        # doing everyday work
    LOW_BATTERY = "LOW_BATTERY"              # needs docking, not yet on the way
    RETURNING_TO_DOCK = "RETURNING_TO_DOCK"  # navigation is taking us there
    DOCKED = "DOCKED"                        # on the dock, not charging
    CHARGING = "CHARGING"                    # battery level rising
    RESUMING = "RESUMING"                    # charged enough, leaving the dock


ALLOWED_TRANSITIONS: dict[RobotState, frozenset[RobotState]] = {
    RobotState.NORMAL: frozenset({RobotState.LOW_BATTERY}),
    RobotState.LOW_BATTERY: frozenset({RobotState.RETURNING_TO_DOCK}),
    RobotState.RETURNING_TO_DOCK: frozenset({RobotState.DOCKED, RobotState.LOW_BATTERY}),
    RobotState.DOCKED: frozenset({RobotState.CHARGING, RobotState.LOW_BATTERY}),
    RobotState.CHARGING: frozenset({RobotState.RESUMING, RobotState.DOCKED}),
    RobotState.RESUMING: frozenset({RobotState.NORMAL, RobotState.LOW_BATTERY}),
}


class InvalidTransitionError(Exception):
    pass


@dataclass(frozen=True)
class Transition:
    timestamp: datetime
    source: RobotState
    target: RobotState
    reason: str


class RobotStateMachine:
    def __init__(self, clock: Clock, events: EventBus,
                 initial: RobotState = RobotState.NORMAL) -> None:
        self._clock = clock
        self._events = events
        self._state = initial
        self._history: list[Transition] = []

    @property
    def state(self) -> RobotState:
        return self._state

    def can_transition(self, target: RobotState) -> bool:
        return target in ALLOWED_TRANSITIONS[self._state]

    def transition_to(self, target: RobotState, reason: str) -> bool:
        """Change state. Returns False (and does nothing) if already in `target`."""
        if target == self._state:
            return False
        if not self.can_transition(target):
            raise InvalidTransitionError(f"{self._state.value} -> {target.value} is not allowed")
        source, self._state = self._state, target
        self._history.append(Transition(self._clock.now(), source, target, reason))
        self._events.publish(EventType.STATE_CHANGED,
                             f"{source.value} -> {target.value} ({reason})",
                             source=source.value, target=target.value, reason=reason)
        return True

    def get_history(self) -> list[Transition]:
        return list(self._history)
