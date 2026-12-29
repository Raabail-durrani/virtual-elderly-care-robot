"""Connect Person 1's home, Person 2 navigation and Person 3 docking."""

from environment import DOCK
from navigation import find_path, handle_new_obstacle


class NavigationAdapter:
    """Use Person 2 A* navigation inside Person 1's virtual home.

    Person 1 positions use (x, y). Person 2 positions use (row, column),
    so this adapter converts coordinates in both directions.
    """

    def __init__(self, environment, robot_position=DOCK):
        self.environment = environment
        self.robot_position = robot_position
        self.system = None
        self.destination = None
        self.current_path = []
        self.active_docking_request_id = None
        self.reroutes = 0

    def bind_system(self, system):
        """Connect Person 3 after RobotSystem has been created."""
        self.system = system

    @staticmethod
    def to_navigation_cell(cell):
        x, y = cell
        return (y, x)

    @staticmethod
    def to_environment_cell(cell):
        row, column = cell
        return (column, row)

    @property
    def is_moving(self):
        return len(self.current_path) > 1

    def plan_to(self, destination):
        """Plan a path from the robot position to an (x, y) destination."""
        navigation_path = find_path(
            self.environment.grid,
            self.to_navigation_cell(self.robot_position),
            self.to_navigation_cell(destination),
        )
        self.destination = destination
        self.current_path = [
            self.to_environment_cell(cell) for cell in navigation_path
        ]
        return self.current_path

    def request_docking(self, request):
        """Accept Person 3's docking request and plan a path to the dock."""
        path = self.plan_to(DOCK)
        if not path:
            return False

        self.active_docking_request_id = request.request_id
        if self.robot_position == DOCK and self.system is not None:
            self.active_docking_request_id = None
            self.system.notify_docking_arrival(request.request_id)
        return True

    def step(self):
        """Move the robot one cell along the current path."""
        if not self.is_moving:
            return self.robot_position

        self.current_path = self.current_path[1:]
        self.robot_position = self.current_path[0]

        if (
            self.robot_position == DOCK
            and self.active_docking_request_id is not None
            and self.system is not None
        ):
            request_id = self.active_docking_request_id
            self.active_docking_request_id = None
            self.system.notify_docking_arrival(request_id)

        return self.robot_position

    def handle_obstacle(self, obstacle):
        """Add an obstacle and reroute if it blocks the current path."""
        if not self.environment.add_obstacle(obstacle):
            return self.current_path, False

        if self.destination is None or not self.current_path:
            return self.current_path, False

        navigation_path, rerouted = handle_new_obstacle(
            self.environment.grid,
            self.to_navigation_cell(self.robot_position),
            self.to_navigation_cell(self.destination),
            [self.to_navigation_cell(cell) for cell in self.current_path],
            self.to_navigation_cell(obstacle),
        )
        if not rerouted:
            return self.current_path, False

        self.reroutes += 1
        self.current_path = [
            self.to_environment_cell(cell) for cell in navigation_path
        ]

        if (
            not self.current_path
            and self.active_docking_request_id is not None
            and self.system is not None
        ):
            request_id = self.active_docking_request_id
            self.active_docking_request_id = None
            self.system.notify_docking_failure(request_id, "No safe path available.")

        return self.current_path, True