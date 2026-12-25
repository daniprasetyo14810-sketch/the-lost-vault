"""Visual-layout integrity tests; no Pygame runtime is required."""
from __future__ import annotations

import unittest

from systems.world import (
    ENEMY_SPAWNS, EXIT_APPROACH_CELL, EXIT_CELL, HEALING_CELL, MAP_HEIGHT,
    MAP_WIDTH, PILLAR_CELLS, RUBBLE_CELLS, ROOMS, START_CELL, TRAP_CELLS,
    TREASURES, TORCH_CELLS, MAIN_ROUTE_CELLS, WAYFINDING_MARKERS, build_world, cell_room,
)
from game.visual_layout import (
    ARCH_CELLS, CRYSTAL_CLUSTER_CELLS, FLOOR_DECORATIONS,
    MOSS_ACCENT_CELLS, TREASURE_ROOM_RUG_CENTERS, VISUAL_TORCH_CELLS,
    WALL_DECORATIONS,
)


class VisualCompositionTests(unittest.TestCase):
    def setUp(self):
        self.tiles, self.room_ids, self.zones = build_world()
        self.special_cells = (
            {START_CELL, HEALING_CELL, EXIT_APPROACH_CELL, EXIT_CELL}
            | {cell for _, _, cell in TREASURES}
            | {cell for _, _, _, cell in ENEMY_SPAWNS}
            | set(TRAP_CELLS) | set(PILLAR_CELLS) | set(RUBBLE_CELLS)
        )

    def test_layout_has_nine_larger_chambers(self):
        self.assertEqual(len(ROOMS), 9)
        self.assertEqual({(room.row, room.col) for room in ROOMS}, {
            (row, col) for row in range(3) for col in range(3)
        })
        for room in ROOMS:
            ox, oy, width, height = room.bounds
            self.assertEqual((width, height), (7, 6))
            floor_cells = [
                (x, y)
                for y in range(oy + 1, oy + height - 1)
                for x in range(ox + 1, ox + width - 1)
                if cell_room(self.room_ids, (x, y)) == room.room_id
            ]
            self.assertEqual(len(floor_cells), 20)

    def test_eight_relics_are_grouped_two_per_treasure_room(self):
        grouped = {}
        for _relic_id, _name, cell in TREASURES:
            room_id = cell_room(self.room_ids, cell)
            grouped[room_id] = grouped.get(room_id, 0) + 1
        self.assertEqual(sorted(grouped.values()), [2, 2, 2, 2])
        self.assertEqual(len(TREASURES), 8)

    def test_wall_decorations_and_torches_are_anchored_to_walls(self):
        for cell, asset_key in WALL_DECORATIONS:
            x, y = cell
            with self.subTest(cell=cell, asset=asset_key):
                self.assertEqual(self.tiles[y][x], "wall")
        self.assertEqual(set(VISUAL_TORCH_CELLS), set(TORCH_CELLS))
        for x, y in VISUAL_TORCH_CELLS:
            with self.subTest(torch=(x, y)):
                self.assertEqual(self.tiles[y][x], "wall")

    def test_arches_are_only_on_open_threshold_cells(self):
        expected = {(8, 4), (16, 4), (20, 6), (16, 10), (8, 10), (4, 12), (8, 16), (16, 16)}
        self.assertEqual(set(ARCH_CELLS), expected)
        for x, y in ARCH_CELLS:
            with self.subTest(arch=(x, y)):
                self.assertEqual(self.tiles[y][x], "corridor")

    def test_main_route_is_a_continuous_serpentine_path(self):
        self.assertGreater(len(MAIN_ROUTE_CELLS), 45)
        self.assertEqual(MAIN_ROUTE_CELLS[0], START_CELL)
        self.assertEqual(MAIN_ROUTE_CELLS[-1], (20, 18))
        for first, second in zip(MAIN_ROUTE_CELLS, MAIN_ROUTE_CELLS[1:]):
            self.assertEqual(abs(first[0] - second[0]) + abs(first[1] - second[1]), 1)
        for x, y in MAIN_ROUTE_CELLS:
            self.assertNotEqual(self.tiles[y][x], "wall")

    def test_wayfinding_markers_are_on_main_route(self):
        route = set(MAIN_ROUTE_CELLS)
        self.assertGreaterEqual(len(WAYFINDING_MARKERS), 10)
        for cell, direction, label in WAYFINDING_MARKERS:
            self.assertIn(cell, route)
            self.assertIn(direction, {"north", "south", "east", "west"})
            self.assertTrue(label)
            self.assertNotIn(cell, self.special_cells)

    def test_route_has_only_two_south_turns(self):
        south_markers = [item for item in WAYFINDING_MARKERS if item[1] == "south"]
        self.assertEqual([cell for cell, _direction, _label in south_markers], [(20, 6), (4, 12)])

    def test_floor_props_do_not_cover_required_gameplay_objects(self):
        floor_cells = {cell for cell, _asset in FLOOR_DECORATIONS}
        for cell, asset_key in FLOOR_DECORATIONS:
            x, y = cell
            with self.subTest(cell=cell, asset=asset_key):
                self.assertNotEqual(self.tiles[y][x], "wall")
                self.assertNotIn(cell, self.special_cells)
        self.assertEqual(len(floor_cells), len(FLOOR_DECORATIONS))

    def test_crystal_and_moss_accents_use_valid_cells(self):
        for label, cells in (("crystal", CRYSTAL_CLUSTER_CELLS), ("moss", MOSS_ACCENT_CELLS)):
            for x, y in cells:
                with self.subTest(kind=label, cell=(x, y)):
                    self.assertTrue(0 <= x < MAP_WIDTH and 0 <= y < MAP_HEIGHT)
                    self.assertNotEqual(self.tiles[y][x], "wall")
                    self.assertNotIn((x, y), self.special_cells)
        for x, y in CRYSTAL_CLUSTER_CELLS:
            self.assertEqual(self.zones[y][x], "crystal")
        for x, y in MOSS_ACCENT_CELLS:
            self.assertEqual(self.zones[y][x], "sanctuary")

    def test_treasure_rugs_are_centered_in_the_four_treasure_rooms(self):
        expected = {"treasure_north", "treasure_west", "treasure_east", "treasure_south"}
        actual = {cell_room(self.room_ids, cell) for cell in TREASURE_ROOM_RUG_CENTERS}
        self.assertEqual(actual, expected)


if __name__ == "__main__":
    unittest.main()
