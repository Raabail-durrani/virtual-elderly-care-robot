import heapq
import time

def manhattan_distance(start, goal):
    return abs(start[0] - goal[0]) + abs(start[1] - goal[1])

def is_walkable(grid, node):
    row, column = node
    rows = len(grid)
    columns = len(grid[0])

    return (
        0 <= row < rows
        and 0 <= column < columns
        and grid[row][column] == 0
    )


def get_neighbors(grid, node):
    row, column = node
    directions = [(-1, 0), (1, 0), (0, -1), (0, 1)]
    neighbors = []

    for row_change, column_change in directions:
        neighbor = (row + row_change, column + column_change)

        if is_walkable(grid, neighbor):
            neighbors.append(neighbor)

    return neighbors

def reconstruct_path(parents, goal):
    path = []
    current = goal

    while current is not None:
        path.append(current)
        current = parents[current]

    path.reverse()
    return path


def find_path(grid, start, goal):
    if not is_walkable(grid, start) or not is_walkable(grid, goal):
        return []

    open_list = []
    heapq.heappush(
        open_list,
        (manhattan_distance(start, goal), 0, start),
    )

    parents = {start: None}
    g_scores = {start: 0}

    while open_list:
        _, current_g, current = heapq.heappop(open_list)

        if current_g > g_scores.get(current, float("inf")):
            continue

        if current == goal:
            return reconstruct_path(parents, goal)

        for neighbor in get_neighbors(grid, current):
            new_g = current_g + 1

            if new_g < g_scores.get(neighbor, float("inf")):
                g_scores[neighbor] = new_g
                parents[neighbor] = current
                f_score = new_g + manhattan_distance(neighbor, goal)

                heapq.heappush(
                    open_list,
                    (f_score, new_g, neighbor),
                )

    return []

def handle_new_obstacle(
    grid,
    current_position,
    goal,
    current_path,
    new_obstacle,
):
    if new_obstacle not in current_path[1:]:
        return current_path, False

    updated_grid = [row[:] for row in grid]
    obstacle_row, obstacle_column = new_obstacle
    updated_grid[obstacle_row][obstacle_column] = 1

    new_path = find_path(updated_grid, current_position, goal)
    return new_path, True

def plan_navigation(
    grid,
    start,
    goal,
    reroutes=0,
    seconds_per_cell=1,
):
    planning_start = time.perf_counter()
    path = find_path(grid, start, goal)
    planning_time = time.perf_counter() - planning_start

    success = len(path) > 0
    path_length = len(path) - 1 if success else 0
    collisions = sum(
        1 for row, column in path if grid[row][column] == 1
    )

    failure_log = []
    if not success:
        failure_log.append("No safe path available.")

    return {
        "success": success,
        "path": path,
        "path_length": path_length,
        "estimated_travel_time_seconds": (
            path_length * seconds_per_cell
        ),
        "planning_time_seconds": round(planning_time, 6),
        "reroutes": reroutes,
        "collisions": collisions,
        "failure_log": failure_log,
    }

