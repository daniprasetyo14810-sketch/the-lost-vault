"""Layout rules and text helpers for the Shattered Seal game header.

This module is deliberately independent from Pygame so the header's geometry
and objective wording can be verified with ordinary unit tests.
"""
from __future__ import annotations

HEADER_FRAME = (28, 6, 1344, 93)
HEADER_SURFACE_HEIGHT = 108
HEADER_SEAL_PANEL = (1068, 19, 282, 69)
HEADER_TITLE_POS = (115, 12)
HEADER_BRAND_POS = (117, 43)
HEADER_LOCATION_POS = (117, 61)
HEADER_OBJECTIVE_LABEL_POS = (124, 80)
HEADER_OBJECTIVE_VALUE_POS = (260, 79)
HEADER_OBJECTIVE_MAX_WIDTH = 770


def objective_text(seal_count: int, rune_progress: int, puzzle_solved: bool,
                   boss_defeated: bool) -> str:
    """Return concise, grammatically correct objective text for the header."""
    if seal_count < 3:
        remaining = max(0, 3 - seal_count)
        noun = "SEAL" if remaining == 1 else "SEALS"
        return f"RECOVER {remaining} ANCIENT {noun}"
    if not puzzle_solved:
        rune_names = ("EMBER", "TIDE", "VERDANT")
        next_rune = rune_names[min(max(rune_progress, 0), 2)]
        return f"ACTIVATE THE {next_rune} RUNE"
    if not boss_defeated:
        return "DEFEAT THE VAULT GUARDIAN"
    return "REACH THE FINAL EXIT GATE"


def fit_text(text: str, measure_width, max_width: int, suffix: str = "…") -> str:
    """Trim text using a font width callback, keeping a visible ellipsis."""
    if max_width <= 0:
        return ""
    if measure_width(text) <= max_width:
        return text
    candidate = text
    while candidate and measure_width(candidate + suffix) > max_width:
        candidate = candidate[:-1]
    return candidate.rstrip() + suffix if candidate else suffix
