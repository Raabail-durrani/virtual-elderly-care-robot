"""Monitoring & Emergency Engine (Person 4) - Virtual Elderly-Care Robot.

Pure Python, no Pygame or database here, so other modules can import it.
Time is passed in as seconds, which makes every rule easy to test.
"""
from dataclasses import dataclass, asdict
from enum import Enum


class State(str, Enum):
    NORMAL = "NORMAL"
    CHECKING = "CHECKING"    # robot is asking "Are you OK?"
    ALERTING = "ALERTING"    # caregiver alerted, waiting for acknowledgement


@dataclass
class Config:
    inactivity_limit: float = 60     # demo values, in seconds
    inactivity_wait: float = 15      # wait for a reply after each question
    fall_wait: float = 8             # falls are more urgent
    user_attempts: int = 3           # questions before alerting the caregiver
    caregiver_wait: float = 20       # wait for acknowledgement
    caregiver_attempts: int = 3      # normal alerts before CRITICAL


@dataclass
class Event:
    time: float
    kind: str        # ASK_USER, GO_TO_USER, ALERT, RESOLVED, INFO
    reason: str      # INACTIVITY, FALL, SOS
    level: str       # INFO, HIGH, CRITICAL
    attempt: int
    room: str
    message: str

    def to_dict(self):
        return asdict(self)


class EmergencyEngine:
    def __init__(self, config=None, on_event=None, start_time=0.0):
        self.cfg = config or Config()
        self.on_event = on_event          # callback for dashboard / robot
        self.log = []
        self.state = State.NORMAL
        self.reason = ""
        self.attempt = 0
        self.room = "unknown"
        self.last_activity = start_time
        self.deadline = None

    # ---------- inputs ----------
    def activity(self, now, room=None):
        """User moved or did something."""
        self.last_activity = now
        if room:
            self.room = room
        # Movement cancels an inactivity check, but NOT a fall check:
        # a person lying on the floor can still move.
        if self.state == State.CHECKING and self.reason == "INACTIVITY":
            self._resolve(now, "Activity detected")

    def fall(self, now, room=None):
        if room:
            self.room = room
        if self.state == State.ALERTING:
            self._emit(now, "INFO", "FALL", "HIGH", "Fall detected during an active alert")
        elif not (self.state == State.CHECKING and self.reason == "FALL"):
            self._start_check(now, "FALL")

    def sos(self, now, room=None):
        """SOS skips all questions and alerts at once."""
        if room:
            self.room = room
        if self.state == State.ALERTING and self.reason == "SOS":
            self._emit(now, "INFO", "SOS", "CRITICAL", "SOS pressed again")
            return
        self._emit(now, "GO_TO_USER", "SOS", "CRITICAL", "Robot go to user")
        self._start_alert(now, "SOS")

    def user_ok(self, now):
        """User answers 'I am OK'. Cannot close an alert already sent."""
        self.last_activity = now
        if self.state == State.CHECKING:
            self._resolve(now, "User confirmed OK")

    def acknowledge(self, now):
        """Caregiver confirms from the dashboard."""
        if self.state == State.ALERTING:
            self.last_activity = now
            self._resolve(now, "Caregiver acknowledged")

    # ---------- clock ----------
    def tick(self, now):
        """Call this on every simulation step."""
        if self.state == State.NORMAL:
            if now - self.last_activity >= self.cfg.inactivity_limit:
                self._start_check(now, "INACTIVITY")
        elif now >= self.deadline:
            if self.state == State.CHECKING:
                if self.attempt < self.cfg.user_attempts:
                    self.attempt += 1
                    self._ask(now)
                else:
                    self._start_alert(now, self.reason)
            else:
                self.attempt += 1
                self._send_alert(now)   # never stops until acknowledged

    # ---------- internal ----------
    def _start_check(self, now, reason):
        self.state, self.reason, self.attempt = State.CHECKING, reason, 1
        self._emit(now, "GO_TO_USER", reason, "HIGH", "Robot go to user")
        self._ask(now)

    def _ask(self, now):
        wait = self.cfg.fall_wait if self.reason == "FALL" else self.cfg.inactivity_wait
        self.deadline = now + wait
        self._emit(now, "ASK_USER", self.reason, "HIGH", "Are you OK?")

    def _start_alert(self, now, reason):
        self.state, self.reason, self.attempt = State.ALERTING, reason, 1
        self._send_alert(now)

    def _send_alert(self, now):
        critical = self.reason == "SOS" or self.attempt > self.cfg.caregiver_attempts
        self.deadline = now + self.cfg.caregiver_wait
        self._emit(now, "ALERT", self.reason, "CRITICAL" if critical else "HIGH",
                   f"{self.reason} alert in {self.room}")

    def _resolve(self, now, message):
        self._emit(now, "RESOLVED", self.reason, "INFO", message)
        self.state, self.reason, self.attempt, self.deadline = State.NORMAL, "", 0, None

    def _emit(self, now, kind, reason, level, message):
        event = Event(now, kind, reason, level, self.attempt, self.room, message)
        self.log.append(event)
        if self.on_event:
            self.on_event(event)
