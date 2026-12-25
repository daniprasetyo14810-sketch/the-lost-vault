import unittest

from systems.world import (
    ENEMY_SPAWNS, EXIT_APPROACH_CELL, HEALING_CELL, MAP_HEIGHT, MAP_WIDTH,
    PILLAR_CELLS, RUBBLE_CELLS, START_CELL, TRAP_CELLS, TREASURES, ROOMS,
    MAIN_ROUTE_CELLS, WAYFINDING_MARKERS, build_world, reachable_cells, validate_world,
)


class DungeonWorldTests(unittest.TestCase):
    def test_dimensions(self):
        tiles, room_ids, zones = build_world()
        self.assertEqual(len(tiles), MAP_HEIGHT)
        self.assertTrue(all(len(row) == MAP_WIDTH for row in tiles))
        self.assertEqual(len(room_ids), MAP_HEIGHT)
        self.assertEqual(len(zones), MAP_HEIGHT)

    def test_required_destinations_reachable(self):
        tiles, _, _ = build_world()
        reachable = reachable_cells(tiles, set(PILLAR_CELLS), START_CELL)
        for _, _, cell in TREASURES:
            self.assertIn(cell, reachable)
        for _, _, _, cell in ENEMY_SPAWNS:
            self.assertIn(cell, reachable)
        self.assertIn(HEALING_CELL, reachable)
        self.assertIn(EXIT_APPROACH_CELL, reachable)

    def test_world_validator(self):
        self.assertEqual(validate_world(), [])

    def test_traps_do_not_overlap_solid_pillars(self):
        self.assertTrue(set(TRAP_CELLS).isdisjoint(set(PILLAR_CELLS)))

    def test_rubble_is_traversable_and_not_overlapped(self):
        tiles, _, _ = build_world()
        self.assertTrue(set(RUBBLE_CELLS).isdisjoint(set(PILLAR_CELLS)))
        self.assertTrue(set(RUBBLE_CELLS).isdisjoint(set(TRAP_CELLS)))
        for x, y in RUBBLE_CELLS:
            self.assertNotEqual(tiles[y][x], "wall")

    def test_only_two_vertical_transitions_create_snake_route(self):
        tiles, _, _ = build_world()
        self.assertEqual(tiles[6][20], "corridor")
        self.assertEqual(tiles[7][20], "corridor")
        self.assertEqual(tiles[12][4], "corridor")
        self.assertEqual(tiles[13][4], "corridor")
        self.assertEqual(tiles[6][4], "wall")
        self.assertEqual(tiles[7][4], "wall")
        self.assertEqual(tiles[12][20], "wall")
        self.assertEqual(tiles[13][20], "wall")
        self.assertEqual(tiles[6][12], "wall")
        self.assertEqual(tiles[7][12], "wall")

    def test_all_rooms_follow_the_serpentine_route(self):
        self.assertEqual(len(ROOMS), 9)
        self.assertEqual(len(WAYFINDING_MARKERS), 11)
        self.assertEqual(MAIN_ROUTE_CELLS[0], START_CELL)
        self.assertEqual(MAIN_ROUTE_CELLS[-1], EXIT_APPROACH_CELL)


if __name__ == "__main__":
    unittest.main()
