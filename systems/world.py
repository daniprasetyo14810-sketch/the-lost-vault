"""Logical dungeon layout for The Lost Vault: Shattered Seal v3.3.1

The world is a clear serpentine expedition route: east across the upper hall,
south at the east guardian arch, west across the crystal zone, south at the
west arch, then east through the forgotten sanctuary to the final gate.
The grid is intentionally simple to read; optional chests and hazards sit in
small side areas inside rooms, while the main route remains unmistakable.
"""
from __future__ import annotations

import json
import os
from collections import deque
from dataclasses import dataclass
from pathlib import Path

MAP_WIDTH = 25
MAP_HEIGHT = 20
ROOM_WIDTH = 7
ROOM_HEIGHT = 6
ROOM_XS = (1, 9, 17)
ROOM_YS = (1, 7, 13)
# A relative LOSTVAULT_CONFIG is resolved from the project folder.
CONFIG_PATH = Path(__file__).resolve().parents[1] / (
    os.environ.get("LOSTVAULT_CONFIG") or "config/dungeon_config.json")
CONFIG = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))


def _cells(key: str) -> tuple[tuple[int, int], ...]:
    return tuple((int(x), int(y)) for x, y in CONFIG.get(key, ()))


START_CELL = tuple(CONFIG["start"])
# The exit gate is part of the fixed wall layout.
EXIT_CELL = (20, 19)
EXIT_APPROACH_CELL = (20, 18)
MOVEMENT_COSTS = {key: float(value) for key, value in CONFIG["movement_costs"].items()}


@dataclass(frozen=True)
class RoomDef:
    room_id: str
    name: str
    row: int
    col: int
    zone: str
    kind: str

    @property
    def origin(self) -> tuple[int, int]:
        return ROOM_XS[self.col], ROOM_YS[self.row]

    @property
    def center(self) -> tuple[int, int]:
        x, y = self.origin
        return x + ROOM_WIDTH // 2, y + ROOM_HEIGHT // 2

    @property
    def bounds(self) -> tuple[int, int, int, int]:
        x, y = self.origin
        return x, y, ROOM_WIDTH, ROOM_HEIGHT


ROOMS = (
    RoomDef("entrance", "FORGOTTEN ENTRANCE", 0, 0, "ancient", "start"),
    RoomDef("treasure_north", "ANCIENT TREASURY", 0, 1, "ancient", "treasure"),
    RoomDef("monster_1", "GUARDIAN OUTPOST", 0, 2, "ancient", "monster"),
    RoomDef("treasure_west", "CRYSTAL CACHE CHAMBER", 1, 0, "crystal", "treasure"),
    RoomDef("healing", "SANCTUARY OF LIGHT", 1, 1, "crystal", "healing"),
    RoomDef("treasure_east", "TIDE VAULT", 1, 2, "crystal", "treasure"),
    RoomDef("monster_2", "LOWER GUARDIAN CRYPT", 2, 0, "sanctuary", "monster"),
    RoomDef("treasure_south", "VERDANT VAULT", 2, 1, "sanctuary", "treasure"),
    RoomDef("exit_room", "FINAL GATE ARENA", 2, 2, "sanctuary", "exit"),
)
ROOM_BY_ID = {room.room_id: room for room in ROOMS}

SEAL_TREASURE_IDS = ("relic_1", "relic_3", "relic_7")
OPTIONAL_TREASURE_IDS = ("relic_2", "relic_4", "relic_5", "relic_6", "relic_8")
TREASURES = tuple((t["id"], t["name"], tuple(t["cell"])) for t in CONFIG["treasures"])

# Three shrines lie along the main route in the intended puzzle order.
RUNE_SHRINES = tuple(
    (r["id"], f"{r['id'].title()} Rune", tuple(r["cell"])) for r in CONFIG["runes"]
)
BOSS_CELL = tuple(CONFIG["boss"])
HEALING_CELL = tuple(CONFIG["healing"])


def _room_of(cell: tuple[int, int]) -> str:
    for room in ROOMS:
        ox, oy = room.origin
        if ox < cell[0] < ox + ROOM_WIDTH - 1 and oy < cell[1] < oy + ROOM_HEIGHT - 1:
            return room.room_id
    raise ValueError(f"Enemy at {cell} is not inside a room")


ENEMY_SPAWNS = tuple(
    (e["id"], e["kind"], _room_of(tuple(e["cell"])), tuple(e["cell"])) for e in CONFIG["enemies"]
)
PICKUPS = tuple((p["item"], tuple(p["cell"])) for p in CONFIG.get("pickups", ()))

# Hazards and obstacles come from the configuration file.
TRAP_CELLS = _cells("traps")
RUBBLE_CELLS = _cells("rubble")
OBSTACLE_CELLS = _cells("obstacles")
PILLAR_CELLS = _cells("pillars") + OBSTACLE_CELLS


def cell_base_cost(cell: tuple[int, int], room_id: str | None) -> float:
    """Cost of entering a cell before any fuzzy risk factor."""
    if cell in RUBBLE_CELLS:
        return MOVEMENT_COSTS["rubble"]
    if cell in TRAP_CELLS:
        return MOVEMENT_COSTS["trap"]
    if room_id in ("monster_1", "monster_2"):
        return MOVEMENT_COSTS["monster_zone"]
    return MOVEMENT_COSTS["floor"]

TORCH_CELLS = (
    (2, 1), (6, 1), (10, 1), (14, 1), (18, 1), (22, 1),
    (2, 7), (6, 7), (10, 7), (14, 7), (18, 7), (22, 7),
    (2, 13), (6, 13), (10, 13), (14, 13), (18, 13), (22, 13),
)

# Main-route polyline follows a simple S shape through the nine chambers.
MAIN_ROUTE_CELLS = tuple(
    [(3, 3), (3, 4)]
    + [(x, 4) for x in range(4, 21)]
    + [(20, y) for y in range(5, 11)]
    + [(x, 10) for x in range(19, 3, -1)]
    + [(4, y) for y in range(11, 17)]
    + [(x, 16) for x in range(5, 21)]
    + [(20, 17), (20, 18)]
)
WAYFINDING_MARKERS = (
    # Upper wing: follow the gold arrows east.
    ((6, 4), "east", "NORTH ROUTE"),
    ((11, 4), "east", "TO ANCIENT SEALS"),
    ((17, 4), "east", "GUARDIAN WING"),
    # Only the eastern connector turns down into the middle wing.
    ((20, 6), "south", "TURN SOUTH"),
    # Middle wing: follow the arrows west.
    ((18, 10), "west", "WEST ROUTE"),
    ((10, 10), "west", "TO SANCTUARY"),
    ((7, 10), "west", "CRYSTAL WING"),
    # Only the western connector turns down into the lower wing.
    ((4, 12), "south", "TURN SOUTH"),
    # Lower wing: continue east to the final gate.
    ((7, 16), "east", "SOUTH ROUTE"),
    ((14, 16), "east", "TO VERDANT VAULT"),
    ((18, 16), "east", "FINAL ARENA"),
)
ROOM_SHORT_NAMES = {
    "entrance": "ENTRANCE", "treasure_north": "TREASURY",
    "monster_1": "GUARDIAN I", "treasure_west": "CRYSTAL CACHE",
    "healing": "SANCTUARY", "treasure_east": "TIDE VAULT",
    "monster_2": "GUARDIAN II", "treasure_south": "VERDANT VAULT",
    "exit_room": "FINAL GATE",
}


def build_world() -> tuple[list[list[str]], list[list[str | None]], list[list[str]]]:
    """Build nine chambers connected as one easy-to-follow serpentine route."""
    tiles = [["wall" for _ in range(MAP_WIDTH)] for _ in range(MAP_HEIGHT)]
    room_ids: list[list[str | None]] = [[None for _ in range(MAP_WIDTH)] for _ in range(MAP_HEIGHT)]
    zones = [["ancient" for _ in range(MAP_WIDTH)] for _ in range(MAP_HEIGHT)]

    # Nine chamber shells with a one-cell wall border and 5x4 walkable interior.
    for room in ROOMS:
        ox, oy = room.origin
        for y in range(oy, oy + ROOM_HEIGHT):
            for x in range(ox, ox + ROOM_WIDTH):
                zones[y][x] = room.zone
                if 0 < x - ox < ROOM_WIDTH - 1 and 0 < y - oy < ROOM_HEIGHT - 1:
                    tiles[y][x] = "floor"
                    room_ids[y][x] = room.room_id

    # Eastbound upper passage opens only the two wall thresholds.
    for left_x, right_x in ((7, 9), (15, 17)):
        for x in range(left_x, right_x + 1):
            tiles[4][x] = "corridor"
            room_ids[4][x] = None
            zones[4][x] = "ancient"

    # Turn south only at the eastern guardian arch.
    for y in (6, 7):
        tiles[y][20] = "corridor"
        room_ids[y][20] = None
        zones[y][20] = "crystal"

    # Westbound middle passage opens only the two wall thresholds.
    for left_x, right_x in ((7, 9), (15, 17)):
        for x in range(left_x, right_x + 1):
            tiles[10][x] = "corridor"
            room_ids[10][x] = None
            zones[10][x] = "crystal"

    # Turn south only at the western arch into the lower guardian crypt.
    for y in (12, 13):
        tiles[y][4] = "corridor"
        room_ids[y][4] = None
        zones[y][4] = "sanctuary"

    # Eastbound lower passage opens only the two wall thresholds.
    for left_x, right_x in ((7, 9), (15, 17)):
        for x in range(left_x, right_x + 1):
            tiles[16][x] = "corridor"
            room_ids[16][x] = None
            zones[16][x] = "sanctuary"

    # Locked gate boundary; player stands at the approach tile.
    tiles[18][20] = "corridor"
    room_ids[18][20] = None
    zones[18][20] = "sanctuary"
    tiles[19][20] = "wall"
    room_ids[19][20] = None
    zones[19][20] = "sanctuary"
    return tiles, room_ids, zones


def cell_room(room_ids: list[list[str | None]], cell: tuple[int, int]) -> str | None:
    x, y = cell
    if not (0 <= x < MAP_WIDTH and 0 <= y < MAP_HEIGHT):
        return None
    return room_ids[y][x]


def reachable_cells(
    tiles: list[list[str]],
    blocked_cells: set[tuple[int, int]] | None = None,
    start: tuple[int, int] = START_CELL,
) -> set[tuple[int, int]]:
    """Four-direction BFS for level validation only (not the gameplay search)."""
    blocked = blocked_cells or set()
    seen = {start}
    queue = deque([start])
    while queue:
        x, y = queue.popleft()
        for nxt in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)):
            nx, ny = nxt
            if not (0 <= nx < MAP_WIDTH and 0 <= ny < MAP_HEIGHT):
                continue
            if nxt in seen or nxt in blocked or tiles[ny][nx] == "wall":
                continue
            seen.add(nxt)
            queue.append(nxt)
    return seen


def validate_world() -> list[str]:
    """Return validation errors; an empty list means the route is traversable."""
    tiles, room_ids, _ = build_world()
    blocked = set(PILLAR_CELLS)
    reachable = reachable_cells(tiles, blocked)
    errors: list[str] = []
    chest_cells = [cell for _, _, cell in TREASURES]
    placed = (chest_cells + [cell for _, _, cell in RUNE_SHRINES]
              + [BOSS_CELL, HEALING_CELL, START_CELL])
    every = (placed + list(TRAP_CELLS) + list(RUBBLE_CELLS) + list(PILLAR_CELLS)
             + [cell for _, cell in PICKUPS] + [cell for *_, cell in ENEMY_SPAWNS])
    outside = [c for c in every if not (0 <= c[0] < MAP_WIDTH and 0 <= c[1] < MAP_HEIGHT)]
    if outside:
        return [f"Cells outside the map: {outside}"]
    if len(set(placed)) != len(placed):
        errors.append("Two objectives share the same cell")
    if any(cost < 1 for cost in MOVEMENT_COSTS.values()):
        errors.append("Movement costs must be at least 1")
    if tuple(t[0] for t in TREASURES) != tuple(f"relic_{i}" for i in range(1, 9)):
        errors.append("Treasures must be relic_1 to relic_8 in order")
    if tuple(r[0] for r in RUNE_SHRINES) != ("ember", "tide", "verdant"):
        errors.append("Runes must be ember, tide, verdant in order")
    walkable = reachable_cells(tiles, blocked | set(chest_cells))
    for _, name, (x, y) in TREASURES:
        if not walkable & {(x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)}:
            errors.append(f"Treasure {name} has no reachable approach cell")
    for cell in placed[len(chest_cells):] + [EXIT_APPROACH_CELL]:
        if cell not in walkable:
            errors.append(f"Objective at {cell} is cut off by walls, obstacles or chests")
    for cell in RUBBLE_CELLS:
        x, y = cell
        if tiles[y][x] == "wall" or cell in PILLAR_CELLS:
            errors.append(f"Rubble at {cell} is not on a traversable tile")
    for cell in TRAP_CELLS:
        x, y = cell
        if cell in blocked:
            errors.append(f"Trap at {cell} overlaps a solid pillar")
        if tiles[y][x] == "wall":
            errors.append(f"Trap at {cell} is placed on a wall")
    for cell in blocked:
        x, y = cell
        if tiles[y][x] == "wall":
            errors.append(f"Pillar at {cell} is placed on a wall")
    objective_cells = (
        {cell for _, _, cell in TREASURES}
        | {cell for _, _, cell in RUNE_SHRINES}
        | {BOSS_CELL, HEALING_CELL, START_CELL, EXIT_APPROACH_CELL}
        | {cell for _, _, _, cell in ENEMY_SPAWNS}
    )
    for cell in objective_cells:
        x, y = cell
        if cell in blocked:
            errors.append(f"Objective at {cell} overlaps a solid pillar")
        if tiles[y][x] == "wall":
            errors.append(f"Objective at {cell} is placed on a wall")
    for _, name, cell in TREASURES:
        if cell not in reachable:
            errors.append(f"Treasure {name} at {cell} is not reachable")
    if HEALING_CELL not in reachable:
        errors.append("Healing room is not reachable")
    for rune_id, rune_name, cell in RUNE_SHRINES:
        if cell not in reachable:
            errors.append(f"Rune shrine {rune_name} is not reachable")
    if BOSS_CELL not in reachable:
        errors.append("Boss arena spawn is not reachable")
    if EXIT_APPROACH_CELL not in reachable:
        errors.append("Exit approach is not reachable")
    for enemy_id, _, _, cell in ENEMY_SPAWNS:
        if cell not in reachable:
            errors.append(f"Enemy spawn {enemy_id} is not reachable")
    for x, y in MAIN_ROUTE_CELLS:
        if not (0 <= x < MAP_WIDTH and 0 <= y < MAP_HEIGHT) or tiles[y][x] == "wall" or ((x, y) in blocked and (x, y) not in OBSTACLE_CELLS):
            errors.append(f"Main route contains an invalid cell: {(x, y)}")
    for first, second in zip(MAIN_ROUTE_CELLS, MAIN_ROUTE_CELLS[1:]):
        if abs(first[0] - second[0]) + abs(first[1] - second[1]) != 1:
            errors.append(f"Main route is not contiguous between {first} and {second}")
    for room in ROOMS:
        if not any(cell_room(room_ids, (x, y)) == room.room_id
                   for y in range(MAP_HEIGHT) for x in range(MAP_WIDTH)):
            errors.append(f"Room {room.room_id} has no walkable cells")
    if len(reachable) == 0:
        errors.append("No reachable cells from the start")
    return errors
