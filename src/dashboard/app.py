"""Person 5: Streamlit caregiver dashboard for the shared robot simulation."""
from __future__ import annotations

import sys
from datetime import datetime, timedelta
from pathlib import Path

import pandas as pd
import streamlit as st

ROOT = Path(__file__).resolve().parents[2]
for folder in (
    ROOT / "app",
    ROOT / "src" / "environment",
    ROOT / "src" / "navigation",
    ROOT / "src" / "battery_scheduler",
    ROOT / "src" / "monitoring_emergency",
):
    path = str(folder)
    if path not in sys.path:
        sys.path.insert(0, path)

from battery.battery_config import BatteryConfig
from battery.battery_manager import RobotActivity
from core.clock import SimulatedClock
from integration.robot_system import RobotSystem, SystemConfig
from scheduler.task import Actor
from scheduler.task_status import Role
from environment import DOCK, ROOMS, TARGETS, HomeEnvironment
from monitoring import EmergencyEngine, Config as EmergencyConfig
from navigation_adapter import NavigationAdapter

st.set_page_config(page_title="Caregiver Dashboard", page_icon="🤖", layout="wide")
st.title("🤖 Virtual Elderly-Care Robot")
st.caption("Person 5 — Caregiver Dashboard & System Integration")


def create_simulation():
    env = HomeEnvironment()
    adapter = NavigationAdapter(env, robot_position=DOCK)
    clock = SimulatedClock(datetime.now().replace(second=0, microsecond=0))
    config = SystemConfig(battery=BatteryConfig(initial_level=68))
    system = RobotSystem(config=config, clock=clock, navigator=adapter)
    adapter.bind_system(system)
    system.load_daily_tasks(ROOT / "src" / "battery_scheduler" / "config" / "daily_tasks.json")
    emergency = EmergencyEngine(config=EmergencyConfig(), start_time=0)
    return {"environment": env, "navigator": adapter, "clock": clock,
            "system": system, "emergency": emergency, "sim_seconds": 0}


if "simulation" not in st.session_state:
    st.session_state.simulation = create_simulation()
sim = st.session_state.simulation
system = sim["system"]
nav = sim["navigator"]
clock = sim["clock"]
emergency = sim["emergency"]

# Advance simulation through explicit controls; no real-world monitoring is implied.
def advance(minutes: int = 1):
    clock.advance(timedelta(minutes=minutes))
    sim["sim_seconds"] += minutes * 60
    system.set_activity(RobotActivity.MOVING if nav.is_moving else RobotActivity.IDLE)
    system.tick()
    nav.step()
    emergency.tick(sim["sim_seconds"])


snapshot = system.get_dashboard_snapshot()
battery = snapshot["battery"]
robot_state = snapshot["robot_state"]
location = sim["environment"].room_of(nav.robot_position) or "Doorway"

m1, m2, m3, m4 = st.columns(4)
m1.metric("Robot location", location)
m2.metric("Battery", f"{battery['level']:.1f}%", battery["status"])
m3.metric("Robot state", robot_state)
m4.metric("Simulation time", clock.now().strftime("%H:%M"))
st.progress(max(0.0, min(1.0, battery["level"] / 100)))
st.caption(f"Grid position: {nav.robot_position} | Charging dock: {DOCK}")

st.divider()
left, right = st.columns(2)
with left:
    st.subheader("💊 Medicine & Routine Reminders")
    tasks = snapshot["tasks"]
    if tasks:
        task_rows = [{"Task": t["name"], "Category": t["category"],
                      "Scheduled": t["scheduled_at"], "Status": t["status"]}
                     for t in tasks]
        st.dataframe(pd.DataFrame(task_rows), use_container_width=True, hide_index=True)
        open_tasks = [t for t in tasks if t["status"] in ("PENDING", "SNOOZED")]
        if open_tasks:
            task_by_id = {task["task_id"]: task for task in open_tasks}
            selected_id = st.selectbox(
                "Select a pending task", list(task_by_id),
                format_func=lambda task_id: f"{task_by_id[task_id]['name']} ({task_by_id[task_id]['status']})"
            )
            # Demo-only helper: move the simulated clock to this task's due time
            # and tick the system so its normal reminder event becomes active.
            with st.expander("🧪 Testing mode (academic demo only)"):
                st.caption("This advances simulated time only; it does not change the scheduler rules or contact anyone.")
                if st.button("Activate selected reminder now", key="activate_demo_reminder"):
                    selected_task = system.scheduler.get_task(selected_id)
                    now = clock.now()
                    target = selected_task.due_at
                    if target > now:
                        delta_minutes = int((target - now).total_seconds() // 60)
                        if (target - now).total_seconds() % 60:
                            delta_minutes += 1
                        advance(delta_minutes)
                    else:
                        system.tick()
                    st.success(f"Demo time: {clock.now():%H:%M}. Reminder checked for {selected_task.name}.")
                    st.rerun()
            a, b = st.columns(2)
            caregiver = Actor("Caregiver", Role.CAREGIVER)
            if a.button("Mark Done", use_container_width=True):
                try:
                    system.mark_task_done(selected_id, caregiver)
                    st.rerun()
                except Exception as exc:
                    st.warning(f"Task cannot be completed yet: {exc}")
            if b.button("Snooze 10 min", use_container_width=True):
                try:
                    system.snooze_task(selected_id, caregiver, minutes=10)
                    st.rerun()
                except Exception as exc:
                    st.warning(f"Task cannot be snoozed: {exc}")
    else:
        st.info("No reminders loaded.")

with right:
    st.subheader("🚨 Emergency Monitoring")
    events = emergency.log
    active = emergency.state.value == "ALERTING"
    if active:
        st.error(f"{emergency.reason} alert — room: {emergency.room}")
        if st.button("Caregiver Acknowledge", type="primary"):
            emergency.acknowledge(sim["sim_seconds"])
            st.rerun()
    elif emergency.state.value == "CHECKING":
        st.warning(f"Robot checking with user — {emergency.reason} ({emergency.room})")
        if st.button("Simulate user OK"):
            emergency.user_ok(sim["sim_seconds"])
            st.rerun()
    else:
        st.success("No active emergency")
    event_rows = [e.to_dict() for e in events[-8:]]
    if event_rows:
        st.dataframe(pd.DataFrame(event_rows), use_container_width=True, hide_index=True)
    else:
        st.caption("No emergency events recorded in this session.")

st.divider()
st.subheader("🧭 Navigation & Robot Controls")
c1, c2, c3 = st.columns(3)
with c1:
    destination = st.selectbox("Send robot to room", list(TARGETS.keys()))
    if st.button("Plan route"):
        path = nav.plan_to(TARGETS[destination])
        if path:
            st.success(f"Route planned: {len(path) - 1} steps")
        else:
            st.error("No safe route found.")
with c2:
    if st.button("Move robot 1 step"):
        nav.step()
        st.rerun()
    if st.button("Advance simulation 1 minute"):
        advance(1)
        st.rerun()
with c3:
    if st.button("Simulate SOS", type="primary"):
        emergency.sos(sim["sim_seconds"], location)
        st.rerun()
    if st.button("Simulate fall event"):
        emergency.fall(sim["sim_seconds"], location)
        st.rerun()

st.divider()
st.subheader("📜 Task History & System Activity")
history = snapshot["history"]
if history:
    st.dataframe(pd.DataFrame(history), use_container_width=True, hide_index=True)
else:
    st.info("No task history yet.")

system_events = system.get_system_events()
if system_events:
    with st.expander("Technical system event log"):
        st.dataframe(pd.DataFrame(system_events), use_container_width=True, hide_index=True)

st.caption("Academic simulation only. Alerts are simulated and do not contact emergency services.")
