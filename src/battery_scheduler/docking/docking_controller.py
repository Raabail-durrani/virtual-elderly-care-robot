"""Automatic docking and charging. Decides WHEN to dock; never HOW to drive there."""
from __future__ import annotations

import logging
from dataclasses import dataclass
from datetime import datetime, timedelta

from battery.battery_manager import BatteryManager
from core.clock import Clock
from core.events import EventBus, EventType, Severity
from integration.interfaces import DockingRequest, NavigationInterface
from state_machine.robot_states import RobotState, RobotStateMachine

logger = logging.getLogger("person3.docking")


@dataclass(frozen=True)
class DockingConfig:
    max_attempts: int = 3
    retry_delay_seconds: float = 120
    docking_timeout_seconds: float = 900
    charge_retry_delay_seconds: float = 120

    def __post_init__(self) -> None:
        if self.max_attempts < 1 or self.docking_timeout_seconds <= 0:
            raise ValueError("max_attempts and docking_timeout_seconds must be positive")
        if self.retry_delay_seconds < 0 or self.charge_retry_delay_seconds < 0:
            raise ValueError("Retry delays cannot be negative")


class DockingController:
    def __init__(self, config: DockingConfig, battery: BatteryManager,
                 machine: RobotStateMachine, navigator: NavigationInterface,
                 clock: Clock, events: EventBus) -> None:
        self.config = config
        self._battery = battery
        self._machine = machine
        self._navigator = navigator
        self._clock = clock
        self._events = events
        self._request: DockingRequest | None = None
        self._request_count = 0
        self._reset_episode()

    def _reset_episode(self) -> None:
        """Forget retry bookkeeping at the start of a new docking episode."""
        self._attempts = 0
        self._gave_up = False
        self._retry_at: datetime | None = None
        self._charge_retry_at: datetime | None = None
        self._expedited = False
        self._urgent_reported = False

    @property
    def active_request(self) -> DockingRequest | None:
        return self._request

    # ---- periodic decision ----------------------------------------------
    def update(self) -> None:
        state = self._machine.state
        now = self._clock.now()

        if state == RobotState.NORMAL:
            if self._battery.is_low_battery():
                self._start_episode("battery at or below low threshold")

        elif state == RobotState.LOW_BATTERY:
            if self._gave_up:
                return
            if self._battery.is_depleted():
                self._give_up("battery empty")
                return
            due = self._retry_at is None or now >= self._retry_at
            # a critical battery skips the retry delay, but only once
            if not due and self._battery.is_critical_battery() and not self._expedited:
                due = self._expedited = True
            if due:
                self._send_request()

        elif state == RobotState.RETURNING_TO_DOCK and self._request:
            waited = now - self._request.requested_at
            if self._battery.is_depleted():
                self._fail("battery empty before reaching the dock")
                self._give_up("battery empty")
            elif waited >= timedelta(seconds=self.config.docking_timeout_seconds):
                self._fail("docking timed out")
            elif self._battery.is_critical_battery() and not self._urgent_reported:
                self._urgent_reported = True
                self._events.publish(EventType.DOCKING_URGENT, "Battery critical on the way",
                                     Severity.CRITICAL, request_id=self._request.request_id)

        elif state == RobotState.DOCKED:
            if (self._charge_retry_at is None or now >= self._charge_retry_at
                    or self._battery.is_critical_battery()):
                self._machine.transition_to(RobotState.CHARGING, "charger engaged")
                self._events.publish(EventType.CHARGING_STARTED, "Charging started",
                                     level=round(self._battery.get_battery_level(), 2))

        elif state == RobotState.CHARGING:
            level = self._battery.get_battery_level()
            if level >= self._battery.config.resume_threshold:
                self._events.publish(EventType.CHARGING_COMPLETED,
                                     f"Charging complete ({level:.1f}%)", level=round(level, 2))
                self._machine.transition_to(RobotState.RESUMING, "resume threshold reached")

        elif state == RobotState.RESUMING:
            if self._battery.is_low_battery():
                self._start_episode("battery low again while resuming")
            else:
                self._machine.transition_to(RobotState.NORMAL, "normal operation resumed")

    # ---- external inputs -------------------------------------------------
    def request_docking(self, reason: str = "manual request") -> bool:
        """Manual docking request. Also retries after the controller gave up."""
        state = self._machine.state
        if state == RobotState.NORMAL:
            self._start_episode(reason)
            return True
        if state == RobotState.LOW_BATTERY:
            self._reset_episode()
            self._send_request()
            return True
        return False  # already returning, docked or charging

    def notify_arrival(self, request_id: str) -> bool:
        if not self._is_current(request_id, "arrival"):
            return False
        self._request = None
        self._charge_retry_at = None
        self._events.publish(EventType.DOCKING_ARRIVED, "Arrived at docking station",
                             request_id=request_id)
        self._machine.transition_to(RobotState.DOCKED, "navigation reported arrival")
        return True

    def notify_failure(self, request_id: str, reason: str) -> bool:
        if not self._is_current(request_id, "failure"):
            return False
        self._fail(reason)
        return True

    def interrupt_charging(self, reason: str, undocked: bool = False) -> bool:
        """Charger stopped. `undocked=True` means the robot also left the dock."""
        state = self._machine.state
        if state != RobotState.CHARGING and not (undocked and state == RobotState.DOCKED):
            logger.warning("Ignored charging interruption in state %s", state.value)
            return False
        self._events.publish(EventType.CHARGING_INTERRUPTED, f"Charging interrupted: {reason}",
                             Severity.WARNING, reason=reason, undocked=undocked)
        self._machine.transition_to(RobotState.DOCKED, reason)
        self._charge_retry_at = self._clock.now() + timedelta(
            seconds=self.config.charge_retry_delay_seconds)
        if undocked:
            self._reset_episode()
            self._machine.transition_to(RobotState.LOW_BATTERY, "left the dock, must return")
        return True

    def place_on_dock(self) -> bool:
        """A person carried the robot to the dock (recovery from a flat battery)."""
        if self._machine.state not in (RobotState.LOW_BATTERY, RobotState.RETURNING_TO_DOCK):
            return False
        self._request = None
        self._reset_episode()
        self._machine.transition_to(RobotState.RETURNING_TO_DOCK, "manual placement")
        self._machine.transition_to(RobotState.DOCKED, "placed on dock by a person")
        return True

    # ---- internals -------------------------------------------------------
    def _start_episode(self, reason: str) -> None:
        self._reset_episode()
        self._machine.transition_to(RobotState.LOW_BATTERY, reason)
        self._send_request()

    def _send_request(self) -> None:
        if self._battery.is_depleted():
            self._give_up("battery empty")
            return
        self._attempts += 1
        self._request_count += 1
        request = DockingRequest(f"DOCK-{self._request_count:03d}", self._clock.now(),
                                 round(self._battery.get_battery_level(), 2),
                                 self._battery.is_critical_battery(), self._attempts)
        # state is set first so that a navigator may answer immediately
        self._request = request
        self._machine.transition_to(RobotState.RETURNING_TO_DOCK, "docking requested")
        self._events.publish(EventType.DOCKING_REQUESTED,
                             f"Docking requested ({request.request_id}, attempt {request.attempt})",
                             request_id=request.request_id, urgent=request.urgent)
        try:
            accepted = self._navigator.request_docking(request)
        except Exception as error:
            logger.exception("Navigator raised an error")
            accepted, problem = False, f"navigator error: {error}"
        else:
            problem = "navigator rejected the request"
        if not accepted and self._request is request:
            self._fail(problem)

    def _is_current(self, request_id: str, kind: str) -> bool:
        current = (self._request is not None and self._request.request_id == request_id
                   and self._machine.state == RobotState.RETURNING_TO_DOCK)
        if not current:
            logger.warning("Ignored stale docking %s for %s", kind, request_id)
        return current

    def _fail(self, reason: str) -> None:
        request_id = self._request.request_id if self._request else None
        self._request = None
        self._events.publish(EventType.DOCKING_FAILED, f"Docking failed: {reason}",
                             Severity.WARNING, request_id=request_id, reason=reason)
        self._machine.transition_to(RobotState.LOW_BATTERY, reason)
        self._retry_at = self._clock.now() + timedelta(seconds=self.config.retry_delay_seconds)
        if self._attempts >= self.config.max_attempts:
            self._give_up(f"{self._attempts} attempts failed")

    def _give_up(self, reason: str) -> None:
        if not self._gave_up:
            self._gave_up = True
            self._events.publish(EventType.DOCKING_UNAVAILABLE,
                                 f"Cannot dock: {reason}. Human help needed.",
                                 Severity.CRITICAL, reason=reason)
