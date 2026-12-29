import pytest

from state_machine.robot_states import InvalidTransitionError, RobotState
from tests.helpers import make_system, run, types

S = RobotState


def machine():
    return make_system()[0].machine


def test_full_valid_cycle_is_recorded():
    m = machine()
    path = [S.LOW_BATTERY, S.RETURNING_TO_DOCK, S.DOCKED, S.CHARGING, S.RESUMING, S.NORMAL]
    for target in path:
        assert m.transition_to(target, "test")
    assert [t.target for t in m.get_history()] == path


def test_invalid_transition_rejected_and_state_unchanged():
    m = machine()
    with pytest.raises(InvalidTransitionError):
        m.transition_to(S.CHARGING, "skip")
    assert m.state == S.NORMAL


def test_same_state_is_ignored():
    m = machine()
    assert m.transition_to(S.NORMAL, "again") is False
    assert m.get_history() == []


def test_low_battery_to_docking_to_charging_to_resume():
    system, clock, nav = make_system(initial_level=25)
    run(system, clock, 1)
    assert system.machine.state == S.RETURNING_TO_DOCK
    run(system, clock, 3)
    assert len(nav.requests) == 1                      # not repeatedly triggered
    assert system.notify_docking_arrival(nav.requests[0].request_id)
    assert system.machine.state == S.DOCKED
    run(system, clock, 1)
    assert system.machine.state == S.CHARGING
    run(system, clock, 70)
    assert system.machine.state == S.NORMAL
    assert "CHARGING_COMPLETED" in types(system)
