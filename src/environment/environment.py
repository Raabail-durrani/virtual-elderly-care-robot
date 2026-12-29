"""Person 1: Virtual Home. Is file mein sirf map ka logic hai (pygame ki zaroorat nahi).
Har position (x, y) = (column, row) hai."""
import json
import random

WIDTH, HEIGHT = 24, 16
FREE, WALL, FURNITURE, OBSTACLE = 0, 1, 2, 3

# room: (x1, y1, x2, y2), dono taraf inclusive
ROOMS = {
    "Bedroom": (1, 1, 10, 6),
    "Kitchen": (12, 1, 22, 6),
    "Living Room": (1, 8, 10, 14),
    "Bathroom": (12, 8, 22, 14),
}
DOORS = [(11, 3), (11, 4), (11, 11), (11, 12), (5, 7), (6, 7), (17, 7), (18, 7)]
# naam: (x, y, width, height)
FURNITURE_ITEMS = {
    "Bed": (1, 1, 3, 4),
    "Wardrobe": (8, 1, 3, 1),
    "Counter": (15, 1, 8, 1),
    "Table": (16, 3, 3, 2),
    "Sofa": (3, 9, 4, 2),
    "TV": (3, 14, 4, 1),
    "Bathtub": (19, 12, 4, 3),
    "Sink": (22, 8, 1, 2),
}
DOCK = (1, 13)
# jahan robot kisi room mein ja kar rukega
TARGETS = {
    "Bedroom": (5, 3),
    "Kitchen": (14, 3),
    "Living Room": (8, 10),
    "Bathroom": (16, 11),
}


class HomeEnvironment:
    def __init__(self):
        self.reset()

    def reset(self):
        self.grid = [[WALL] * WIDTH for _ in range(HEIGHT)]
        for x1, y1, x2, y2 in ROOMS.values():
            for y in range(y1, y2 + 1):
                for x in range(x1, x2 + 1):
                    self.grid[y][x] = FREE
        for x, y in DOORS:
            self.grid[y][x] = FREE
        for fx, fy, w, h in FURNITURE_ITEMS.values():
            for y in range(fy, fy + h):
                for x in range(fx, fx + w):
                    self.grid[y][x] = FURNITURE

    def in_bounds(self, cell):
        x, y = cell
        return 0 <= x < WIDTH and 0 <= y < HEIGHT

    def is_free(self, cell):
        return self.in_bounds(cell) and self.grid[cell[1]][cell[0]] == FREE

    def neighbors(self, cell):
        """Person 2 ke A* ke liye: upar, neeche, left, right ke khali cells."""
        x, y = cell
        around = [(x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)]
        return [c for c in around if self.is_free(c)]

    def room_of(self, cell):
        x, y = cell
        for name, (x1, y1, x2, y2) in ROOMS.items():
            if x1 <= x <= x2 and y1 <= y <= y2:
                return name
        return "Doorway" if cell in DOORS else None

    def add_obstacle(self, cell):
        """Dock aur room targets par obstacle nahi lag sakta."""
        if not self.is_free(cell) or cell == DOCK or cell in TARGETS.values():
            return False
        self.grid[cell[1]][cell[0]] = OBSTACLE
        return True

    def remove_obstacle(self, cell):
        if self.in_bounds(cell) and self.grid[cell[1]][cell[0]] == OBSTACLE:
            self.grid[cell[1]][cell[0]] = FREE
            return True
        return False

    def add_random_obstacle(self):
        free = [(x, y) for y in range(HEIGHT) for x in range(WIDTH)
                if self.is_free((x, y)) and (x, y) not in DOORS
                and (x, y) != DOCK and (x, y) not in TARGETS.values()]
        if not free:
            return None
        cell = random.choice(free)
        self.add_obstacle(cell)
        return cell

    def to_json(self, path="map.json"):
        with open(path, "w") as f:
            json.dump({"width": WIDTH, "height": HEIGHT, "grid": self.grid,
                       "dock": DOCK, "targets": TARGETS, "rooms": ROOMS}, f)
