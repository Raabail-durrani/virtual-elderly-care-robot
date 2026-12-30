# Virtual Elderly-Care Robot Simulation

## Group Members

| Sr. No. | Student Name | Roll Number |
|---|---|---|
| 1 | Mubeen Qureshi | F23BARIN1M01020 |
| 2 | Bushra Shamaim | F23BARIN1M01022 |
| 3 | Javeria Javeed | F23BARIN1M01044 |
| 4 | Imsa Ismail | F23BARIN1M01092 |
| 5 | Raabail Durrani (Group Leader) | F23BARIN1M01062 |

**Program:** BS Artificial Intelligence  
**University:** The Islamia University of Bahawalpur  
**Course:** Robotics  
**Semester Project:** Fall 2026  
**Project Supervisor:** Mr Muzammil Ur Rehman

## Project Summary

The Virtual Elderly-Care Robot Simulation is a software-based simulation of a home-care robot for an elderly person living alone. The robot operates in a virtual multi-room home consisting of a bedroom, kitchen, living room, bathroom, furniture, obstacles, doors, and a charging dock.

The system helps the elderly user by providing medicine and daily-routine reminders, monitoring inactivity and simulated emergency events, and displaying robot status, alerts, task history, and system events on a caregiver dashboard. The robot navigates autonomously between rooms, avoids walls, furniture, and obstacles, reroutes when a new obstacle blocks its path, manages its battery, and returns to the charging dock when the battery becomes low.

This is a rule-based simulation. It does not use physical robot hardware, real sensors, camera input, a machine-learning model, or a training dataset, and it does not contact actual emergency services.

## Main Features

- Virtual home with bedroom, kitchen, living room, bathroom, doors, furniture, obstacles, and charging dock
- Autonomous navigation using the A* pathfinding algorithm
- Collision checking before every movement step
- Dynamic rerouting when a new obstacle blocks the planned route
- Medicine and daily-routine reminders with Done, Snooze, and Missed states
- Battery drain, low-battery detection, automatic docking, and charging
- Emergency monitoring for simulated SOS, fall, and inactivity events
- Retry-based emergency escalation and caregiver acknowledgement
- Caregiver dashboard showing robot location, battery, robot state, reminders, alerts, task history, and technical event logs
- Integration demos connecting the environment, navigation, battery scheduler, and emergency engine

## Modules

### Person 1: Virtual Home and Environment

Creates the virtual home and occupancy grid. The grid contains free cells, walls, furniture, and obstacles. This module also provides room targets, doors, the charging dock, dynamic obstacle placement, and the Pygame environment view.

### Person 2: Navigation and Obstacle Avoidance — Raabail Durrani (Group Leader)

Implements A* path planning, Manhattan-distance heuristic, collision checks, dynamic rerouting, failure-case logging, navigation metrics, and the standalone navigation demo. Raabail also prepared the coordinate adapter, integration demos, project structure, and group GitHub repository organization.

### Person 3: Battery and Task Scheduler — Javeria Javeed

Manages battery drain and charging, low- and critical-battery states, automatic docking requests, medicine and routine reminders, Done/Snooze/Missed task states, task history, and the robot state machine.

### Person 4: Monitoring and Emergency Engine

Handles simulated SOS, fall, and inactivity events. It asks the user whether they are okay, sends the robot to the user when required, escalates unacknowledged alerts, and closes an incident after caregiver acknowledgement.

### Person 5: Caregiver Dashboard and System Integration

Provides the Streamlit caregiver dashboard. The dashboard displays robot status and location, battery information, reminders, emergency alerts, navigation controls, task history, and technical system events. It also allows the user to plan routes, move the robot step by step, advance simulation time, respond to reminders, simulate emergencies, and acknowledge alerts.

## Technologies Used

- Python
- Pygame for the virtual-home environment view
- Streamlit for the caregiver dashboard
- A* search algorithm for autonomous navigation
- Git and GitHub for collaboration and submission

## Project Structure

```text
.
├── app/
│   ├── navigation_adapter.py
│   ├── integration_demo.py
│   └── emergency_integration_demo.py
├── docs/
├── src/
│   ├── environment/
│   ├── navigation/
│   ├── battery_scheduler/
│   ├── monitoring_emergency/
│   └── dashboard/
├── tests/
├── README.md
└── requirements.txt
```

## How to Run the Dashboard

Run these commands from the repository root:

```bash
pip install -r src/dashboard/requirements.txt
pip install -r src/environment/requirements.txt
pip install -r src/battery_scheduler/requirements.txt
streamlit run src/dashboard/app.py
```

## How to Run the Integration Demos

Low-battery docking demo:

```bash
python app/integration_demo.py
```

Emergency-response demo:

```bash
python app/emergency_integration_demo.py
```

Standalone navigation demo:

```bash
python src/navigation/demo_navigation.py
```

## Battery and Charging Behaviour

- Battery becomes low at 25%.
- Battery becomes critical at 10%.
- At low battery, the system requests docking.
- The navigation module plans a safe route to the charging dock.
- Charging increases the battery by 1% per simulated minute.
- At 80%, charging is complete and the robot resumes normal operation.

## Limitations

- This project is a software simulation only.
- No physical robot, real sensors, or camera input is used.
- Emergency events are simulated for testing.
- The system is not a medical device.
- The dashboard does not contact real emergency services.
- Robot movement is grid-based and uses four directions: up, down, left, and right.

## Future Scope

- Transfer the logic to a physical robot using Raspberry Pi and ROS 2
- Add distance and motion sensors
- Add camera-based fall detection
- Add LiDAR mapping
- Add Urdu voice interaction
- Add mobile notifications for caregivers
