# Virtual Elderly-Care Robot: Battery & Task Scheduler

**Person 3 module** (supporting role: State Machine & Timing Logic).
This is a **software simulation**. It controls no physical battery, charger or motors.

## Features
- Battery drain (moving / idle), charging, low and critical detection, history
- Automatic docking with retries, timeout and charging-interruption recovery
- Medicine and routine reminders: done, snooze, missed, daily recurrence, history
- Six-state finite state machine that rejects invalid transitions
- Injectable clock, structured events, JSON configuration and export

## Install and run
Requires Python 3.11+. The module itself uses only the standard library; `pytest` is needed for tests.

```bash
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt

python main.py                         # full day, finishes instantly
python main.py --delay 0.4             # slower, for a live demonstration
python main.py --scenario failures     # blocked path and interrupted charging
python main.py --export snapshot.json  # dashboard data as JSON
pytest                                 # run the tests
```
The event log is written to `logs/simulation.log`.

## Folder structure
| Folder | Contents |
|---|---|
| `core/` | Clocks and the event bus |
| `battery/` | `BatteryConfig`, `BatteryManager` |
| `docking/` | `DockingController` |
| `scheduler/` | `Task`, `TaskScheduler`, enums |
| `state_machine/` | `RobotStateMachine` |
| `integration/` | `RobotSystem` (public API), interfaces and mocks |
| `simulation/` | Accelerated simulation engine |
| `config/` | Thresholds, rates, daily tasks |
| `tests/` | pytest suite |

`core/` and `docking/` were added to the suggested layout so that shared tools and docking rules each have one home.

## Architecture
```mermaid
flowchart LR
  P1[Person 1: Environment] -- set_activity --> RS[RobotSystem]
  P2[Person 2: Navigation] -- arrival / failure --> RS
  RS --> B[BatteryManager]
  RS --> D[DockingController]
  RS --> S[TaskScheduler]
  D --> B
  D --> M[RobotStateMachine]
  D -- DockingRequest --> P2
  B & D & M & S --> E[EventBus]
  E --> P4[Person 4: Monitoring]
  E --> P5[Person 5: Dashboard]
```

## State machine
```mermaid
stateDiagram-v2
  [*] --> NORMAL
  NORMAL --> LOW_BATTERY: level <= low
  LOW_BATTERY --> RETURNING_TO_DOCK: request sent
  RETURNING_TO_DOCK --> DOCKED: arrival
  RETURNING_TO_DOCK --> LOW_BATTERY: failure or timeout
  DOCKED --> CHARGING: charger engaged
  DOCKED --> LOW_BATTERY: removed from dock
  CHARGING --> DOCKED: interrupted
  CHARGING --> RESUMING: level >= resume
  RESUMING --> NORMAL
  RESUMING --> LOW_BATTERY: still low
```
Asking for the current state again does nothing, so a transition is never triggered twice.

## Task workflow
```mermaid
flowchart TD
  A[PENDING] --> B{Due time reached?}
  B -- no --> A
  B -- "yes, within miss window" --> C[Reminder sent]
  B -- "far too late" --> X[MISSED]
  C -- user or caregiver confirms --> D[DONE]
  C -- snooze --> E[SNOOZED] --> B
  C -- no reply before deadline --> X
  D & X -- daily task --> N[New PENDING task for tomorrow]
```
Rules:
- Time passing never makes a task `DONE`; a named user or caregiver must confirm it.
- A dose that is long overdue is marked `MISSED` without a late prompt, to avoid a double dose.
- Confirmation is accepted no earlier than 60 minutes before the scheduled time.
- While docking or charging, exercise and routine reminders wait (up to 180 minutes after their time). Medicine and meal reminders still appear.

## Configuration
Edit `config/default_config.json`. Units: battery in percent, rates in percent per minute.

| Setting | Default |
|---|---|
| `initial_level` / `low` / `critical` / `resume` | 100 / 25 / 10 / 80 |
| `movement_drain_per_minute` / `idle_drain_per_minute` | 0.5 / 0.08 |
| `charging_rate_per_minute` | 1.0 |
| docking `max_attempts` / `retry_delay` / `timeout` | 3 / 120 s / 900 s |
| `miss_window_minutes` / `default_snooze_minutes` / `max_snoozes` | 30 / 10 / 3 |

The defaults are suggestions for a demo, not measured hardware values or medical guidance.

## Scheduling example
```python
from datetime import timedelta
from integration.robot_system import RobotSystem
from scheduler.task import Actor
from scheduler.task_status import Recurrence, Role, TaskCategory, TaskPriority

robot = RobotSystem()
task = robot.add_task("Morning medicine", robot.clock.now() + timedelta(minutes=5),
                      category=TaskCategory.MEDICINE, priority=TaskPriority.HIGH,
                      recurrence=Recurrence.DAILY)
robot.tick()   # call this about once a second or once a minute in your main loop
robot.mark_task_done(task.task_id, Actor("Sara", Role.CAREGIVER))
```

## Integration guide
Create one `RobotSystem(config, clock, navigator)` and call `tick()` regularly.

| Member | What to use |
|---|---|
| Person 1 | `set_activity(RobotActivity.MOVING or IDLE)` |
| Person 2 | Implement `request_docking(DockingRequest) -> bool`; then call `notify_docking_arrival(id)` or `notify_docking_failure(id, reason)` |
| Person 4 | `events.subscribe(handler)`; watch `CRITICAL_BATTERY`, `BATTERY_DEPLETED`, `TASK_MISSED`, `DOCKING_UNAVAILABLE` |
| Person 5 | `get_dashboard_snapshot()`, `get_battery_status()`, `get_robot_state()`, `get_pending_tasks()`, `get_task_history()`, `get_system_events(after_sequence)`, `add_task()`, `mark_task_done()`, `snooze_task()`, `request_docking()` |

Person 2 adapter:
```python
class TeamNavigator:
    def __init__(self, navigation):
        self.navigation = navigation      # Person 2's object

    def request_docking(self, request):
        return self.navigation.go_to_dock(request.request_id)  # their method name
```

## Important classes and methods, in plain words
- **`BatteryManager`** is the fuel gauge. `consume_battery(minutes, activity)` lowers it, `charge_battery(minutes)` raises it, `is_low_battery()` and `is_critical_battery()` compare it with the limits.
- **`RobotStateMachine`** is the rulebook. `transition_to(state, reason)` changes state only if the move is allowed.
- **`DockingController`** is the decision maker. `update()` looks at battery and state and chooses the next step.
- **`TaskScheduler`** is the diary. `update()` sends reminders and finds missed tasks; `mark_task_done()` and `snooze_task()` record replies.
- **`EventBus`** is the noticeboard. Modules post events; others subscribe.
- **`RobotSystem`** is the front door that connects the parts.
- **`SimulationEngine`** fast-forwards time and imitates the user and navigator.

## Sample output
```text
[Mon 08:00] [ 97.5%] TASK_REMINDER         REMINDER [HIGH] Morning medicine: Take the morning tablets after water
[Mon 08:32] [ 89.1%] TASK_SNOOZED          Breakfast reminder snoozed until 08:42
[Mon 13:13] [ 25.0%] LOW_BATTERY           Battery low (25.0%)
[Mon 13:13] [ 25.0%] DOCKING_REQUESTED     Docking requested (DOCK-001, attempt 1)
[Mon 13:17] [ 23.4%] CHARGING_STARTED      Charging started
[Mon 14:14] [ 80.4%] CHARGING_COMPLETED    Charging complete (80.4%)
[Mon 14:15] [ 80.3%] TASK_MISSED           MISSED: Afternoon medicine
```

## Known limitations
- Data is held in memory and lost on restart. JSON is export only.
- Roles are checked, but there is no login, so the caller's identity is trusted.
- Not thread safe: call it from one loop.
- Recurrence is daily only. Changing a daily task's time also moves its future occurrences.
- A missed task cannot later be changed to done.
- Times are local and naive; daylight-saving changes are not handled.
- Battery behaviour is linear, and a long gap between ticks is applied to the current state in one step.

## Future improvements
SQLite persistence, authentication, weekly recurrence, late-intake notes by a caregiver, a non-linear battery model and a web API for the dashboard.
