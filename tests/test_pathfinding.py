import unittest

from ai.pathfinding import astar_search, astar_to_any_goal


class AStarTests(unittest.TestCase):
    def test_straight_path(self):
        tiles = [["floor"] * 5 for _ in range(3)]
        result = astar_search(tiles, (0, 1), (4, 1))
        self.assertTrue(result.found)
        self.assertEqual(result.path, [(0, 1), (1, 1), (2, 1), (3, 1), (4, 1)])
        self.assertEqual(result.cost, 4)

    def test_avoids_wall(self):
        tiles = [
            ["floor", "wall", "floor"],
            ["floor", "wall", "floor"],
            ["floor", "floor", "floor"],
        ]
        result = astar_search(tiles, (0, 0), (2, 0))
        self.assertTrue(result.found)
        self.assertEqual(result.cost, 6)
        self.assertIn((1, 2), result.path)

    def test_prefers_lower_weighted_cost_not_fewer_steps(self):
        tiles = [["floor"] * 5 for _ in range(3)]
        # The direct middle route is short but expensive.
        costs = {(x, 1): 5.0 for x in range(1, 4)}
        result = astar_search(tiles, (0, 1), (4, 1), cell_costs=costs)
        self.assertTrue(result.found)
        self.assertNotIn((2, 1), result.path)
        self.assertEqual(result.cost, 6.0)

    def test_blocked_goal_is_unreachable(self):
        tiles = [["floor"] * 3 for _ in range(3)]
        blocked = {(1, 0), (1, 1), (1, 2)}
        result = astar_search(tiles, (0, 1), (2, 1), blocked_cells=blocked)
        self.assertFalse(result.found)

    def test_find_any_goal(self):
        tiles = [["floor"] * 5 for _ in range(3)]
        result = astar_to_any_goal(tiles, (0, 1), [(4, 1), (0, 2)])
        self.assertTrue(result.found)
        self.assertEqual(result.goal, (0, 2))
        self.assertEqual(result.cost, 1)

    def test_start_already_is_goal(self):
        tiles = [["floor"] * 2 for _ in range(2)]
        result = astar_search(tiles, (1, 1), (1, 1))
        self.assertTrue(result.found)
        self.assertEqual(result.path, [(1, 1)])
        self.assertEqual(result.cost, 0)


if __name__ == "__main__":
    unittest.main()
