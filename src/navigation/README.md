# Navigation & Obstacle Avoidance Module

This module is part of the Virtual Elderly-Care Robot Simulation project.

It receives a ready-made occupancy grid, the robot's current location, and the destination. It then calculates the shortest safe path using the A* search algorithm.

## Grid Format

The occupancy grid is a two-dimensional Python list:

- `0` means an empty and walkable cell.
- `1` means an obstacle cell.

Locations use `(row, column)` coordinates.

Example:

```python
grid = [
    [0, 0, 0],
    [0, 1, 0],
    [0, 0, 0],
]

start = (0, 0)
goal = (2, 2)
```

## Main Functions

### `find_path(grid, start, goal)`

Returns the shortest safe path from the start location to the goal location.

It returns an empty list if no safe path is available.

### `handle_new_obstacle(grid, current_position, goal, current_path, new_obstacle)`

Checks whether a new obstacle blocks the robot's current path.

If the path is blocked, it runs A* again from the robot's current position and returns the new path with `True`.

If the path is not blocked, it returns the current path with `False`.

### `plan_navigation(grid, start, goal, reroutes=0, seconds_per_cell=1)`

Returns navigation results and metrics, including:

- Success or failure
- Planned path
- Path length
- Estimated travel time
- Planning time
- Number of reroutes
- Number of collisions
- Failure log

## Run the Demo

```bash
python demo_navigation.py
```

The demo shows:

1. Normal shortest-path navigation
2. Dynamic rerouting around a new obstacle
3. Failure handling when no safe path is available

## Integration

The simulation should provide the occupancy grid, robot position, and destination to this module.

The returned path can then be used to move the robot step by step in the Pygame simulation.