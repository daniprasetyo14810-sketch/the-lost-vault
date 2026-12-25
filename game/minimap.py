"""Pure helpers for the compact expedition minimap."""
from __future__ import annotations

ZONE_COLORS = {
    "ancient": (117, 82, 62),
    "crystal": (60, 112, 147),
    "sanctuary": (83, 112, 68),
}
WALL_COLOR = (36, 39, 51)
UNKNOWN_ZONE_COLOR = (66, 69, 81)


def tile_color(tile_kind: str, zone: str) -> tuple[int, int, int]:
    if tile_kind == "wall":
        return WALL_COLOR
    return ZONE_COLORS.get(zone, UNKNOWN_ZONE_COLOR)


def cell_origin(origin: tuple[int, int], cell_size: int, x: int, y: int) -> tuple[int, int]:
    return origin[0] + x * cell_size, origin[1] + y * cell_size


def marker_color(kind: str) -> tuple[int, int, int]:
    return {
        "player": (245, 245, 235),
        "seal": (239, 190, 82),
        "cache": (103, 184, 231),
        "rune": (181, 142, 223),
        "healing": (85, 204, 219),
        "boss": (221, 73, 87),
        "exit": (235, 218, 167),
    }.get(kind, (180, 180, 180))
