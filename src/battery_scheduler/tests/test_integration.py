import json
from datetime import timedelta
from pathlib import Path

import pytest

from battery.battery_manager import RobotActivity
from integration.interfaces import MockMonitoring, MockNavigator
from integration.robot_system import SystemConfig
from scheduler.task_status import TaskCategory, TaskStatus
from state_machine.robot_states import RobotState
from tests.helpers import START, make_system, run, types

S = RobotState
ROOT = Path(__file__).resolve().parents[1]


def charging_system(level=20):
    system, clock, nav = make_system(initial_level=level)
    run(system, clock, 1)
    system.notify_docking_arrival(nav.requests[-1].request_id)
    run(system, clock, 1)
    assert system.machine.state == S.CHARGING
    return system, clock, nav


def test_battery_drain_triggers_docking_request():
    system, clock, nav = make_system(initial_level=30)
    system.set_activity(RobotActivity.MOVING)
    run(system, clock, 10)
    assert nav.requests and nav.requests[0].battery_level <= 25


def test_charging_restores_battery():
    system, clock, _ = charging_system()
    before = system.battery.get_battery_level()
    run(system, clock, 10)
    assert system.battery.get_battery_level() == pytest.approx(before + 10)


def test_charges_to_100_when_configured():
    system, clock, nav = make_system(initial_level=20, resume_threshold=100)
    run(system, clock, 1)
    system.notify_docking_arrival(nav.requests[0].request_id)
    run(system, clock, 100)
    assert max(r.level_after for r in system.battery.get_battery_history()) == 100
    assert system.machine.state == S.NORMAL and "BATTERY_FULL" in types(system)


def test_rejected_requests_retry_then_give_up_then_manual_retry():
    system, clock, nav = make_system(MockNavigator(accept=False), initial_level=20)
    run(system, clock, 30)
    assert len(nav.requests) == 3
    assert types(system).count("DOCKING_UNAVAILABLE") == 1
    assert system.machine.state == S.LOW_BATTERY
    nav.accept = True
    assert system.request_docking()
    assert system.machine.state == S.RETURNING_TO_DOCK


def test_navigator_exception_is_treated_as_failure():
    class Broken:
        def request_docking(self, request):
            raise RuntimeError("boom")

    system, clock, _ = make_system(Broken(), initial_level=20)
    run(system, clock, 1)
    assert system.machine.state == S.LOW_BATTERY and "DOCKING_FAILED" in types(system)


def test_docking_timeout_and_stale_arrival():
    system, clock, nav = make_system(initial_level=50)
    system.request_docking()
    run(system, clock, 15)
    assert "DOCKING_FAILED" in types(system)
    assert system.notify_docking_arrival(nav.requests[0].request_id) is False


def test_interrupted_charging_recovers():
    system, clock, _ = charging_system()
    assert system.docking.interrupt_charging("power cut")
    assert system.machine.state == S.DOCKED
    run(system, clock, 2)
    assert system.machine.state == S.CHARGING


def test_undocked_during_charging_requests_docking_again():
    system, clock, nav = charging_system()
    system.docking.interrupt_charging("bumped", undocked=True)
    run(system, clock, 1)
    assert system.machine.state == S.RETURNING_TO_DOCK and len(nav.requests) == 2


def test_critical_battery_interrupt_resumes_immediately():
    system, clock, _ = charging_system(level=5)
    system.docking.interrupt_charging("power cut")
    run(system, clock, 1)
    assert system.machine.state == S.CHARGING


def test_flat_battery_needs_a_person():
    system, clock, _ = make_system(initial_level=0)
    run(system, clock, 2)
    assert "DOCKING_UNAVAILABLE" in types(system)
    assert system.docking.place_on_dock()
    run(system, clock, 2)
    assert system.machine.state == S.CHARGING and system.battery.get_battery_level() > 0


def test_non_essential_deferred_but_medicine_still_reminds():
    system, clock, _ = charging_system()
    walk = system.add_task("Walk", START + timedelta(minutes=5), category=TaskCategory.EXERCISE)
    system.add_task("Medicine", START + timedelta(minutes=5), category=TaskCategory.MEDICINE)
    run(system, clock, 10)
    reminded = [e.data["name"] for e in system.events.get_events() if e.type.value == "TASK_REMINDER"]
    assert reminded == ["Medicine"]
    run(system, clock, 70)
    assert system.machine.state == S.NORMAL
    assert system.scheduler.get_task(walk.task_id).reminded_at is not None


def test_deferral_has_a_limit():
    system, clock, _ = make_system(MockNavigator(accept=False), initial_level=20)
    walk = system.add_task("Walk", START + timedelta(minutes=5), category=TaskCategory.EXERCISE)
    run(system, clock, 186)
    assert system.scheduler.get_task(walk.task_id).status == TaskStatus.MISSED


def test_monitoring_and_dashboard_interfaces():
    system, clock, _ = make_system()
    monitoring = MockMonitoring()
    system.events.subscribe(monitoring.handle_event)
    system.add_task("Medicine", START + timedelta(minutes=1))
    run(system, clock, 40)
    assert [a.type.value for a in monitoring.alerts] == ["TASK_MISSED"]
    json.dumps(system.get_dashboard_snapshot())
    json.dumps(system.get_system_events())
    assert system.get_robot_state() == "NORMAL"


def test_failing_subscriber_does_not_stop_robot():
    system, clock, _ = make_system()
    system.events.subscribe(lambda event: 1 / 0)
    system.add_task("Medicine", START + timedelta(minutes=1))
    run(system, clock, 2)
    assert "TASK_REMINDER" in types(system)


def test_shipped_config_and_tasks_load():
    system, _, _ = make_system(config=SystemConfig.load(ROOT / "config/default_config.json"))
    assert len(system.load_daily_tasks(ROOT / "config/daily_tasks.json")) == 5


def test_demo_runs_end_to_end(capsys):
    import main
    engine = main.run_daily(delay=0)
    today = {t.name: t.status for t in engine.system.scheduler.get_all_tasks()
             if t.scheduled_at.date() == main.START.date()}
    assert today["Afternoon medicine"] == TaskStatus.MISSED
    assert sum(s == TaskStatus.DONE for s in today.values()) == 4
    out = capsys.readouterr().out
    for marker in ("LOW_BATTERY", "DOCKING_REQUESTED", "CHARGING_STARTED", "TASK_SNOOZED",
                   "RESUMING -> NORMAL"):
        assert marker in out
