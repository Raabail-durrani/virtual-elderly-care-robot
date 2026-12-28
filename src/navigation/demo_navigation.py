from navigation import (
    find_path,
    handle_new_obstacle,
    plan_navigation,
)


def run_demo():
    start = (0, 0)
    goal = (2, 2)

    normal_grid = [
        [0, 0, 0],
        [0, 1, 0],
        [0, 0, 0],
    ]

    blocked_grid = [
        [0, 1, 0],
        [1, 1, 0],
        [0, 0, 0],
    ]

    print("Case 1: Normal Navigation")
    normal_result = plan_navigation(normal_grid, start, goal)
    print("Success:", normal_result["success"])
    print("Path:", normal_result["path"])
    print("Path length:", normal_result["path_length"])
    print(
        "Estimated travel time:",
        normal_result["estimated_travel_time_seconds"],
        "seconds",
    )
    print("Collisions:", normal_result["collisions"])
    print()

    print("Case 2: Dynamic Rerouting")
    original_path = find_path(normal_grid, start, goal)

    new_path, rerouted = handle_new_obstacle(
        normal_grid,
        start,
        goal,
        original_path,
        (0, 1),
    )

    print("Original path:", original_path)
    print("New obstacle:", (0, 1))
    print("New path:", new_path)
    print("Rerouted:", rerouted)
    print("Reroute count:", 1 if rerouted else 0)
    print()

    print("Case 3: No Safe Path")
    blocked_result = plan_navigation(blocked_grid, start, goal)
    print("Success:", blocked_result["success"])
    print("Path:", blocked_result["path"])
    print("Failure log:", blocked_result["failure_log"])


if __name__ == "__main__":
    run_demo()