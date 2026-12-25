import unittest

from ai.agent import build_tour_problem
from systems.world import (
    ENEMY_SPAWNS, EXIT_APPROACH_CELL, HEALING_CELL, MAP_HEIGHT, MAP_WIDTH,
    PILLAR_CELLS, RUBBLE_CELLS, START_CELL, TRAP_CELLS, TREASURES, build_world,
)


class AgentTourProblemTests(unittest.TestCase):
    def test_dungeon_tour_matrix_has_all_eight_treasures(self):
        tiles, room_ids, _ = build_world()
        blocked = set(PILLAR_CELLS)
        blocked.update(cell for _, _, cell in TREASURES)
        blocked.update(cell for _, _, _, cell in ENEMY_SPAWNS)
        for y in range(MAP_HEIGHT):
            for x in range(MAP_WIDTH):
                if tiles[y][x] == "wall":
                    blocked.add((x, y))
        costs = {}
        for y in range(MAP_HEIGHT):
            for x in range(MAP_WIDTH):
                cell = (x, y)
                if tiles[y][x] == "wall":
                    continue
                if cell in RUBBLE_CELLS:
                    costs[cell] = 2.0
                elif cell in TRAP_CELLS or room_ids[y][x] in ("monster_1", "monster_2"):
                    costs[cell] = 4.0
                else:
                    costs[cell] = 1.0
        problem = build_tour_problem(
            tiles, START_CELL, [(i, cell) for i, _, cell in TREASURES],
            EXIT_APPROACH_CELL, HEALING_CELL,
            blocked_cells=blocked, cell_costs=costs,
        )
        self.assertEqual(len(problem.target_node_indices), 8)
        self.assertEqual(len(problem.distance_matrix), 11)
        for i in problem.target_node_indices:
            self.assertTrue(any(problem.distance_matrix[0][i] < float("inf") for _ in [0]))
        self.assertTrue(all(problem.distance_matrix[i][problem.exit_index] < float("inf")
                            for i in problem.target_node_indices))


if __name__ == "__main__":
    unittest.main()
