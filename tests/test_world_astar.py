import unittest

from ai.pathfinding import astar_to_any_goal
from systems.world import (
    ENEMY_SPAWNS, EXIT_APPROACH_CELL, MAP_HEIGHT, MAP_WIDTH, PILLAR_CELLS, RUBBLE_CELLS,
    START_CELL, TRAP_CELLS, TREASURES, build_world,
)


class DungeonAStarIntegrationTests(unittest.TestCase):
    def test_all_treasures_have_reachable_approach_cells(self):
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

        for chest_id, name, chest_cell in TREASURES:
            x, y = chest_cell
            goals = [(x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)]
            result = astar_to_any_goal(
                tiles, START_CELL, goals,
                blocked_cells=blocked, cell_costs=costs,
            )
            self.assertTrue(result.found, f"No A* route to approach {name} ({chest_id})")
            self.assertIn(result.goal, goals)

    def test_greedy_astar_can_visit_all_eight_treasures_then_exit(self):
        tiles, room_ids, _ = build_world()
        blocked_static = set(PILLAR_CELLS)
        blocked_static.update(cell for _, _, _, cell in ENEMY_SPAWNS)
        for y in range(MAP_HEIGHT):
            for x in range(MAP_WIDTH):
                if tiles[y][x] == "wall":
                    blocked_static.add((x, y))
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

        remaining = list(TREASURES)
        current = START_CELL
        visited = []
        while remaining:
            candidates = []
            blocked = set(blocked_static)
            blocked.update(chest_cell for _, _, chest_cell in remaining)
            for chest_id, name, chest_cell in remaining:
                x, y = chest_cell
                goals = [(x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)]
                result = astar_to_any_goal(
                    tiles, current, goals,
                    blocked_cells=blocked, cell_costs=costs,
                )
                if result.found:
                    candidates.append((result.cost, len(result.path), name, chest_id, result))
            self.assertTrue(candidates, "No remaining treasure is reachable")
            _, _, _, selected_id, selected_result = min(candidates, key=lambda x: (x[0], x[1], x[2]))
            visited.append(selected_id)
            current = selected_result.goal
            remaining = [item for item in remaining if item[0] != selected_id]

        exit_result = astar_to_any_goal(
            tiles, current, [EXIT_APPROACH_CELL],
            blocked_cells=blocked_static, cell_costs=costs,
        )
        self.assertTrue(exit_result.found, "Exit must be reachable after all treasures")
        self.assertEqual(len(visited), 8)
        self.assertEqual(set(visited), {item[0] for item in TREASURES})


if __name__ == "__main__":
    unittest.main()
