"""Shared builders for repeatable AI experiments."""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from ai.agent import build_tour_problem
from systems.world import (
    ENEMY_SPAWNS, EXIT_APPROACH_CELL, HEALING_CELL, MAP_HEIGHT, MAP_WIDTH,
    PILLAR_CELLS, RUBBLE_CELLS, cell_base_cost, START_CELL, TRAP_CELLS, TREASURES, build_world,
)


def create_static_tour_problem():
    tiles, room_ids, _ = build_world()
    blocked = set(PILLAR_CELLS)
    blocked.update(cell for _, _, cell in TREASURES)  # every treasure chest is solid
    blocked.update(cell for _, _, _, cell in ENEMY_SPAWNS)
    for y in range(MAP_HEIGHT):
        for x in range(MAP_WIDTH):
            if tiles[y][x] == "wall":
                blocked.add((x, y))
    blocked.discard(START_CELL)

    costs = {}
    for y in range(MAP_HEIGHT):
        for x in range(MAP_WIDTH):
            cell = (x, y)
            if tiles[y][x] == "wall":
                continue
            costs[cell] = cell_base_cost(cell, room_ids[y][x])

    return build_tour_problem(
        tiles, START_CELL, [(chest_id, cell) for chest_id, _, cell in TREASURES],
        EXIT_APPROACH_CELL, HEALING_CELL,
        blocked_cells=blocked, cell_costs=costs,
    )
