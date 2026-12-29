"""Run Person 1 + Person 2 + Person 3 together without Person 4 or 5."""

import sys
from datetime import datetime, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for folder in (
    ROOT / "app",
    ROOT / "src" / "environment",
    ROOT / "src" / "navigation",
    ROOT / "src" / "battery_scheduler",
):
    sys.path.insert(0, str(folder))

from battery.battery_config import BatteryConfig
from battery.battery_manager import RobotActivity
from core.clock import SimulatedClock
from environment import DOCK, TARGETS, HomeEnvironment
from integration.robot_system import RobotSystem, SystemConfig
from navigation_adapter import NavigationAdapter


def main():
    environment = HomeEnvironment()
    adapter = NavigationAdapter(environment, robot_position=TARGETS["Kitchen"])

    clock = SimulatedClock(datetime(2026, 1, 5, 8, 0))
    config = SystemConfig(
        battery=BatteryConfig(initial_level=26, movement_drain_per_minute=0.5)
    )
    system = RobotSystem(config=config, clock=clock, navigator=adapter)
    adapter.bind_system(system)

    print("Robot starts in Kitchen:", adapter.robot_position)
    print("Dock:", DOCK)

    for minute in range(1, 81):
        clock.advance(timedelta(minutes=1))
        system.set_activity(
            RobotActivity.MOVING if adapter.is_moving else RobotActivity.IDLE
        )
        system.tick()
        adapter.step()
        adapter.step()

        battery = system.get_battery_status()["level"]
        print(
            f"Minute {minute:02d}: position={adapter.robot_position} "
            f"battery={battery:.1f}% state={system.get_robot_state()}"
        )

        if system.get_robot_state() == "CHARGING" and battery >= 30:
            print("Integration successful: robot reached the dock and charging started.")
            break


if __name__ == "__main__":
    main()