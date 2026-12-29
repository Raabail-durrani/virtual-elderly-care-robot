from datetime import timedelta

import pytest

from scheduler.task import Actor
from scheduler.task_scheduler import (DuplicateTaskError, InvalidTaskOperation,
                                      TaskNotFoundError, UnauthorizedError)
from scheduler.task_status import Recurrence, Role, TaskCategory, TaskStatus
from tests.helpers import START, make_system, run, types

USER = Actor("Mrs. Khan", Role.ELDERLY_USER)


def setup(minutes_ahead=5, **options):
    system, clock, _ = make_system()
    task = system.add_task("Medicine", START + timedelta(minutes=minutes_ahead),
                           category=TaskCategory.MEDICINE, **options)
    return system, clock, task


def status(system, task):
    return system.scheduler.get_task(task.task_id).status


def test_creation_fields():
    system, _, task = setup()
    assert task.task_id == "TASK-0001" and task.status == TaskStatus.PENDING
    assert task.created_at == START and task.snooze_minutes == 10
    assert system.get_pending_tasks()[0]["name"] == "Medicine"
    assert system.scheduler.get_upcoming_tasks(timedelta(minutes=10))[0].task_id == task.task_id


def test_reminder_fires_once_at_scheduled_time():
    system, clock, _ = setup()
    run(system, clock, 4)
    assert "TASK_REMINDER" not in types(system)
    run(system, clock, 10)
    assert types(system).count("TASK_REMINDER") == 1


def test_passing_time_never_marks_done_and_missed_at_deadline():
    system, clock, task = setup()
    run(system, clock, 34)
    assert status(system, task) == TaskStatus.PENDING
    run(system, clock, 1)
    assert status(system, task) == TaskStatus.MISSED
    assert types(system).count("TASK_MISSED") == 1


def test_done_needs_authorised_actor():
    system, clock, task = setup()
    run(system, clock, 5)
    with pytest.raises(UnauthorizedError):
        system.mark_task_done(task.task_id, Actor("auto", Role.SYSTEM))
    done = system.mark_task_done(task.task_id, USER)
    assert done.status == TaskStatus.DONE and done.completed_by == "Mrs. Khan"
    with pytest.raises(InvalidTaskOperation):
        system.mark_task_done(task.task_id, USER)


def test_late_confirmation_rejected_even_without_a_tick():
    system, clock, task = setup()
    run(system, clock, 5)
    clock.advance(timedelta(hours=2))
    with pytest.raises(InvalidTaskOperation):
        system.mark_task_done(task.task_id, USER)
    assert status(system, task) == TaskStatus.MISSED


def test_long_overdue_task_is_missed_without_prompting_a_late_dose():
    system, clock, task = setup()
    clock.advance(timedelta(hours=3))
    system.tick()
    assert status(system, task) == TaskStatus.MISSED
    assert "TASK_REMINDER" not in types(system)


def test_snooze_reschedules():
    system, clock, task = setup()
    run(system, clock, 5)
    snoozed = system.snooze_task(task.task_id, USER, 15)
    assert snoozed.status == TaskStatus.SNOOZED
    assert snoozed.due_at == clock.now() + timedelta(minutes=15)
    assert snoozed.scheduled_at == task.scheduled_at
    run(system, clock, 14)
    assert types(system).count("TASK_REMINDER") == 1
    run(system, clock, 1)
    assert types(system).count("TASK_REMINDER") == 2
    assert status(system, task) == TaskStatus.PENDING


def test_snooze_rules():
    system, clock, task = setup()
    with pytest.raises(InvalidTaskOperation):
        system.snooze_task(task.task_id, USER)          # no reminder yet
    run(system, clock, 5)
    with pytest.raises(InvalidTaskOperation):
        system.snooze_task(task.task_id, USER, 500)     # too long
    for _ in range(3):
        system.snooze_task(task.task_id, USER, 1)
        run(system, clock, 1)
    with pytest.raises(InvalidTaskOperation):
        system.snooze_task(task.task_id, USER, 1)       # limit reached


def test_daily_recurrence_creates_one_next_occurrence():
    system, clock, task = setup(recurrence=Recurrence.DAILY)
    run(system, clock, 5)
    system.mark_task_done(task.task_id, USER)
    tasks = system.scheduler.get_all_tasks()
    assert len(tasks) == 2
    assert tasks[1].scheduled_at == task.scheduled_at + timedelta(days=1)
    assert tasks[1].series_id == task.series_id and tasks[1].task_id != task.task_id
    with pytest.raises(InvalidTaskOperation):           # cannot confirm tomorrow today
        system.mark_task_done(tasks[1].task_id, USER)


def test_multi_day_gap_records_every_missed_day():
    system, clock, _ = setup(recurrence=Recurrence.DAILY)
    clock.advance(timedelta(days=3))
    system.tick()
    assert types(system).count("TASK_MISSED") == 3


def test_duplicates_rejected():
    system, _, task = setup()
    with pytest.raises(DuplicateTaskError):
        system.add_task(" medicine ", task.scheduled_at)


def test_update_delete_and_history():
    system, _, task = setup()
    updated = system.scheduler.update_task(task.task_id, name="New name")
    assert updated.name == "New name"
    with pytest.raises(InvalidTaskOperation):
        system.scheduler.update_task(task.task_id, status=TaskStatus.DONE)
    system.scheduler.delete_task(task.task_id)
    with pytest.raises(TaskNotFoundError):
        system.scheduler.get_task(task.task_id)
    assert [h["action"] for h in system.get_task_history()] == ["ADDED", "UPDATED", "DELETED"]


def test_returned_tasks_are_copies():
    system, _, task = setup()
    task.status = TaskStatus.DONE
    assert status(system, task) == TaskStatus.PENDING
