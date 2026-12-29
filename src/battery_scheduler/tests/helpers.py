from datetime import datetime, timedelta

from battery.battery_config import BatteryConfig
from core.clock import SimulatedClock
from integration.interfaces import MockNavigator
from integration.robot_system import RobotSystem, SystemConfig

START = datetime(2026, 1, 5, 8, 0)


def make_system(navigator=None, config=None, **battery):
    clock = SimulatedClock(START)
    config = config or SystemConfig(battery=BatteryConfig(**battery))
    navigator = navigator or MockNavigator()
    return RobotSystem(config, clock, navigator), clock, navigator


def run(system, clock, minutes):
    """Advance one simulated minute at a time."""
    for _ in range(minutes):
        clock.advance(timedelta(minutes=1))
        system.tick()


def types(system):
    return [e.type.value for e in system.events.get_events()]
