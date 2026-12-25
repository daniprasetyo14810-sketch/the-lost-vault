"""Small layout and palette helpers for the Shattered Seal HUD skin.

Kept independent from Pygame so sizing rules can be tested on any platform.
"""
from __future__ import annotations

HUD_PALETTE = {
    "frame_shadow": (7, 8, 13),
    "frame_base": (17, 18, 27),
    "frame_bronze": (135, 99, 58),
    "frame_inner": (43, 37, 39),
    "panel_surface": (25, 29, 42),
    "card_surface": (27, 31, 44),
    "card_header": (48, 40, 42),
    "gold_highlight": (225, 180, 91),
    "gold_muted": (173, 128, 71),
}

MINIMAP_CELL_SIZE = 3
MINIMAP_TOP_GAP = 29
MINIMAP_LEGEND_GAP = 49


def keycap_width(key: str) -> int:
    """Width for compact key badges, clamped to the controls card column."""
    return max(22, min(43, 10 + len(key) * 6))


def minimap_geometry(
    rect_x: int,
    rect_y: int,
    rect_width: int,
    map_columns: int,
    map_rows: int,
    cell_size: int = MINIMAP_CELL_SIZE,
    top_gap: int = MINIMAP_TOP_GAP,
) -> tuple[tuple[int, int], tuple[int, int]]:
    """Return centered minimap origin and pixel size inside its HUD card."""
    if min(rect_width, map_columns, map_rows, cell_size) <= 0:
        raise ValueError("Minimap dimensions and cell size must be positive")
    map_width = map_columns * cell_size
    map_height = map_rows * cell_size
    origin = (rect_x + (rect_width - map_width) // 2, rect_y + top_gap)
    return origin, (map_width, map_height)


def minimap_legend_fits(rect_width: int, item_count: int = 3) -> bool:
    """Check whether the compact marker legend fits inside the HUD card."""
    if rect_width <= 0 or item_count < 0:
        return False
    # Each item reserves 49 px including marker, short label, and spacing.
    return 18 + item_count * MINIMAP_LEGEND_GAP <= rect_width
