"""Run: python -m unittest -v"""
import unittest
from environment import HomeEnvironment, DOCK, TARGETS


def reachable(env, start):
    seen, todo = {start}, [start]
    while todo:
        for n in env.neighbors(todo.pop()):
            if n not in seen:
                seen.add(n)
                todo.append(n)
    return seen


class TestHome(unittest.TestCase):
    def setUp(self):
        self.env = HomeEnvironment()

    def test_all_rooms_reachable_from_dock(self):
        cells = reachable(self.env, DOCK)
        for name, target in TARGETS.items():
            self.assertIn(target, cells, name)

    def test_walls_and_furniture_blocked(self):
        self.assertFalse(self.env.is_free((0, 0)))
        self.assertFalse(self.env.is_free((1, 1)))
        self.assertFalse(self.env.is_free((-1, 5)))

    def test_add_and_remove_obstacle(self):
        self.assertTrue(self.env.add_obstacle((6, 5)))
        self.assertFalse(self.env.is_free((6, 5)))
        self.assertTrue(self.env.remove_obstacle((6, 5)))
        self.assertTrue(self.env.is_free((6, 5)))

    def test_dock_protected(self):
        self.assertFalse(self.env.add_obstacle(DOCK))

    def test_blocked_door_has_other_route(self):
        self.env.add_obstacle((11, 3))
        self.env.add_obstacle((11, 4))
        self.assertIn(TARGETS["Kitchen"], reachable(self.env, DOCK))


if __name__ == "__main__":
    unittest.main()
