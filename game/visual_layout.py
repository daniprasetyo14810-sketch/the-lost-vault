"""Presentation-only decoration anchors for The Lost Vault v3.3.1"""
from systems.world import TORCH_CELLS

# Decorative objects remain on solid wall cells and never alter navigation.
WALL_DECORATIONS = (
    ((4, 1), "furn_banner"), ((1, 3), "furn_cobweb"), ((1, 4), "furn_barrels"),
    ((12, 1), "furn_banner"), ((9, 2), "furn_bookshelf"), ((15, 2), "furn_chains"),
    ((20, 1), "furn_chains"), ((17, 3), "furn_bones"), ((23, 4), "furn_cobweb"),
    ((2, 7), "furn_banner"), ((1, 9), "furn_barrel"), ((7, 11), "furn_cobweb"),
    ((11, 7), "furn_banner"), ((9, 8), "furn_chains"), ((15, 11), "furn_books"),
    ((19, 7), "furn_banner"), ((17, 8), "furn_cobweb"), ((23, 11), "furn_pot_big"),
    ((3, 13), "furn_banner"), ((1, 15), "furn_bones"), ((7, 17), "furn_chains"),
    ((11, 13), "furn_banner"), ((9, 14), "furn_cobweb"), ((15, 17), "furn_bookshelf"),
    ((19, 13), "furn_banner"), ((17, 15), "furn_bones"), ((23, 17), "furn_chains"),
)
VISUAL_TORCH_CELLS = TORCH_CELLS

# Arches exist only at the six actual door thresholds in the S-shaped route.
ARCH_CELLS = (
    (8, 4), (16, 4), (20, 6),
    (16, 10), (8, 10), (4, 12),
    (8, 16), (16, 16),
)

FLOOR_DECORATIONS = (
    ((2, 4), "furn_crates"), ((6, 2), "furn_pot_small"),
    ((10, 5), "furn_scrolls"), ((14, 2), "furn_pot_amphora"),
    ((18, 4), "furn_bones"), ((22, 2), "furn_crates"),
    ((3, 8), "furn_bones"), ((6, 9), "furn_pot_small"),
    ((10, 9), "furn_scrolls"), ((13, 11), "furn_book_candle"),
    ((18, 9), "furn_rubble"), ((22, 9), "furn_pot_broken"),
    ((4, 14), "furn_bones"), ((6, 15), "furn_pot_broken"),
    ((10, 17), "furn_scrolls"), ((14, 15), "furn_rubble"),
    ((18, 17), "furn_bones"), ((21, 17), "furn_pot_amphora"),
)

TREASURE_ROOM_RUG_CENTERS = ((12, 3), (4, 10), (20, 10), (12, 16))
CRYSTAL_CLUSTER_CELLS = ((3, 9), (6, 9), (18, 9), (22, 8))
MOSS_ACCENT_CELLS = ((4, 17), (5, 14), (10, 15), (14, 15), (18, 17), (21, 15))
ENTRANCE_RUNNER_CELLS = ((3, 2), (3, 3), (3, 4))
