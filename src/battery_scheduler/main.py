"""Command-line demonstration.  Run: python main.py  (--help for options)."""
from __future__ import annotations

import argparse
import json
import logging
import time
from datetime import datetime, timedelta
from pathlib import Path

from core.events import Event, EventType
from integration.interfaces import MockMonitoring
from integration.robot_system import SystemConfig
from simulation.simulation_engine import Response, SimulatedNavigator, SimulationEngine

ROOT = Path(__file__).resolve().parent
START = datetime(2026, 1, 5, 7, 55)
HIDDEN = {EventType.TASK_ADDED}


def make_printer(engine: SimulationEngine, delay: float):
    def show(event: Event) -> None:
        if event.type in HIDDEN:
            return
        level = engine.system.battery.get_battery_level()
        label = "STATE" if event.type == EventType.STATE_CHANGED else event.type.value
        print(f"[{event.timestamp:%a %H:%M}] [{level:5.1f}%] {label:<21} {event.message}")
        time.sleep(delay)
    return show


def heartbeat(engine: SimulationEngine) -> None:
    now = engine.clock.now()
    if now.minute == 0:
        status = engine.system.get_battery_status()
        print(f"[{now:%a %H:%M}] [{status['level']:5.1f}%] {'status':<21} "
              f"state={engine.system.get_robot_state()} battery={status['status']}")


def run_daily(delay: float) -> SimulationEngine:
    engine = SimulationEngine(
        START, SystemConfig.load(ROOT / "config/default_config.json"),
        responses={
            "Morning medicine": [Response("done")],
            "Breakfast reminder": [Response("snooze"), Response("done")],
            "Afternoon medicine": [Response("ignore")],
            "Evening walk": [Response("done", 10)],
            "Night medicine": [Response("done")],
        })
    engine.system.events.subscribe(make_printer(engine, delay))
    monitoring = MockMonitoring()
    engine.system.events.subscribe(monitoring.handle_event)
    engine.system.load_daily_tasks(ROOT / "config/daily_tasks.json")
    print("=== Virtual Elderly-Care Robot: daily routine (simulated time) ===")
    engine.run_until(START.replace(hour=21, minute=30), heartbeat)

    print("\n=== Task summary for today ===")
    for task in engine.system.scheduler.get_all_tasks():
        if task.scheduled_at.date() == START.date():
            print(f"  {task.name:<20} {task.status.value:<8} {task.completed_by or ''}")
    print(f"Alerts exposed to Person 4: {[a.type.value for a in monitoring.alerts]}")
    return engine


def run_failures(delay: float) -> SimulationEngine:
    config = SystemConfig.load(ROOT / "config/default_config.json")
    config = SystemConfig(
        config.battery.__class__(initial_level=26, movement_drain_per_minute=2.0),
        config.docking, config.scheduler)
    engine = SimulationEngine(START, config, navigator=SimulatedNavigator(failures=1),
                              movement_minutes_per_hour=60)
    engine.system.events.subscribe(make_printer(engine, delay))
    print("=== Fault scenario: blocked path, then interrupted charging ===")
    engine.run_until(START + timedelta(minutes=25))
    engine.system.docking.interrupt_charging("power cut (simulated)")
    engine.run_until(START + timedelta(minutes=40))
    engine.system.docking.interrupt_charging("robot bumped off dock", undocked=True)
    engine.run_until(START + timedelta(minutes=130))
    return engine


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--scenario", choices=["daily", "failures"], default="daily")
    parser.add_argument("--delay", type=float, default=0.0,
                        help="pause in seconds after each event (useful for a live demo)")
    parser.add_argument("--export", type=Path, help="write a JSON dashboard snapshot")
    args = parser.parse_args()

    (ROOT / "logs").mkdir(exist_ok=True)
    logging.basicConfig(filename=ROOT / "logs/simulation.log", filemode="w",
                        level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")

    engine = (run_daily if args.scenario == "daily" else run_failures)(args.delay)
    if args.export:
        args.export.write_text(json.dumps(engine.system.get_dashboard_snapshot(), indent=2),
                               encoding="utf-8")
        print(f"Snapshot written to {args.export}")


if __name__ == "__main__":
    main()
