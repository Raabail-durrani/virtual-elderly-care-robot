import pytest

from battery.battery_config import BatteryConfig
from battery.battery_manager import BatteryStatus, RobotActivity
from tests.helpers import make_system, types


def battery(**kwargs):
    return make_system(**kwargs)[0].battery


def test_initial_level():
    assert battery().get_battery_level() == 100
    assert battery(initial_level=60).get_battery_level() == 60


def test_movement_drains_faster_than_idle():
    b = battery()
    assert b.consume_battery(10, RobotActivity.MOVING) == pytest.approx(5.0)
    assert b.consume_battery(10, RobotActivity.IDLE) == pytest.approx(0.8)


def test_charging():
    b = battery(initial_level=50)
    assert b.charge_battery(20) == pytest.approx(20)
    assert b.get_battery_level() == pytest.approx(70)


@pytest.mark.parametrize("level,low,critical", [(26, False, False), (25, True, False),
                                                (10, True, True)])
def test_threshold_boundaries(level, low, critical):
    b = battery(initial_level=level)
    assert (b.is_low_battery(), b.is_critical_battery()) == (low, critical)


def test_limits():
    b = battery()
    b.charge_battery(500)
    assert b.get_battery_level() == 100
    b.consume_battery(10_000, RobotActivity.MOVING)
    assert b.get_battery_level() == 0
    assert b.status() == BatteryStatus.DEPLETED


@pytest.mark.parametrize("minutes", [-1, float("nan"), float("inf")])
def test_invalid_duration_rejected(minutes):
    with pytest.raises(ValueError):
        battery().consume_battery(minutes)


@pytest.mark.parametrize("bad", [{"initial_level": 101}, {"low_threshold": 5},
                                 {"charging_rate_per_minute": 0},
                                 {"idle_drain_per_minute": -1}])
def test_invalid_config_rejected(bad):
    with pytest.raises(ValueError):
        BatteryConfig(**bad)


def test_low_event_once_and_rearms_after_recharge():
    system = make_system(initial_level=26)[0]
    system.battery.consume_battery(5, RobotActivity.MOVING)
    system.battery.consume_battery(5, RobotActivity.MOVING)
    assert types(system).count("LOW_BATTERY") == 1
    system.battery.charge_battery(30)
    system.battery.consume_battery(60, RobotActivity.MOVING)
    assert types(system).count("LOW_BATTERY") == 2


def test_history_and_status():
    b = battery()
    b.consume_battery(2, RobotActivity.MOVING)
    record = b.get_battery_history()[-1]
    assert (record.action, record.level_before, record.level_after) == ("MOVING", 100, 99)
    assert b.get_battery_status()["status"] == "NORMAL"
