"""Connect Person 4 emergency events to Person 1 + Person 2 navigation."""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for folder in (
    ROOT / "app",
    ROOT / "src" / "environment",
    ROOT / "src" / "navigation",
    ROOT / "src" / "monitoring_emergency",
):
    sys.path.insert(0, str(folder))

from environment import DOCK, TARGETS, HomeEnvironment
from monitoring import EmergencyEngine
from navigation_adapter import NavigationAdapter


def main():
    environment = HomeEnvironment()
    adapter = NavigationAdapter(environment, robot_position=DOCK)

    def handle_event(event):
        print(
            f"{event.time:02.0f}s {event.kind}: {event.message} "
            f"(room={event.room}, level={event.level})"
        )
        if event.kind == "GO_TO_USER" and event.room in TARGETS:
            adapter.plan_to(TARGETS[event.room])

    engine = EmergencyEngine(on_event=handle_event)
    print("Robot starts at dock:", adapter.robot_position)
    print("Simulated fall in Bathroom at 1s")

    for second in range(0, 36):
        if second == 1:
            engine.fall(second, "Bathroom")
        if second == 30:
            engine.acknowledge(second)

        engine.tick(second)
        adapter.step()
        adapter.step()

        if second in (1, 5, 10, 17, 25, 30):
            print(
                f"{second:02d}s robot={adapter.robot_position} "
                f"emergency_state={engine.state.value}"
            )

    print("Emergency integration successful.")


if __name__ == "__main__":
    main()