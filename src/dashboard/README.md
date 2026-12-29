# Person 5: Caregiver Dashboard & Integration

The Streamlit dashboard reads the actual shared modules:
- Person 1: `HomeEnvironment`, room map and room targets
- Person 2: `NavigationAdapter` and A* path planning
- Person 3: `RobotSystem`, battery state, scheduler, reminders and task history
- Person 4: `EmergencyEngine`, SOS/fall/inactivity states and event log

## Run from the repository root

```bash
pip install -r src/dashboard/requirements.txt
pip install -r src/environment/requirements.txt
pip install -r src/battery_scheduler/requirements.txt
streamlit run src/dashboard/app.py
```

The dashboard uses a session-scoped simulated clock. Use the dashboard controls to advance time, move the robot, test reminders, trigger simulated SOS/fall events, and acknowledge alerts. It is an academic simulation only; it does not monitor a real person or contact emergency services.
