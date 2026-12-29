# Monitoring & Emergency Engine (Person 4)

## Run
    python -m unittest -v        # 10 tests
    pip install pygame
    python demo.py

## Rules
| Trigger | What happens |
|---|---|
| No activity for 60 s | Robot goes to user and asks up to 3 times (15 s each), then alerts caregiver |
| Fall event | Same, but 8 s each. Movement alone does not cancel it |
| SOS button | CRITICAL alert at once, no questions |
| Alert not acknowledged | Sent again every 20 s; CRITICAL from the 4th alert |

Only the caregiver can close a sent alert. Times are short for the demo and can be changed in `Config`.

## How teammates connect
    engine = EmergencyEngine(on_event=handle_event)
    engine.tick(now)              # every simulation step

| Member | Connection |
|---|---|
| 1 Environment | Call `engine.activity(now, room)` when the user moves; `engine.fall(now, room)` for a fall event |
| 2 Navigation | On event `GO_TO_USER`, plan a path to `event.room` |
| 3 Scheduler | On Done or Snooze, call `engine.activity(now)` |
| 5 Dashboard | Save `event.to_dict()`; the Acknowledge button calls `engine.acknowledge(now)` |

## Limits
- Simulation only. No real sensors and no real emergency services.
- No sleep hours yet, so a sleeping user would trigger the inactivity check.

## Viva lines
- "I made an engine with three states: Normal, Checking and Alerting."
- "Inactivity and falls are checked with the user first, to reduce false alarms."
- "SOS skips the check because the user is asking for help."
- "An alert repeats until the caregiver acknowledges it."
