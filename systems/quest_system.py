"""Quest progression rules for The Lost Vault: Shattered Seal.

This module is intentionally independent from Pygame so the mission and puzzle
rules can be tested as ordinary Python logic.
"""
from __future__ import annotations

from dataclasses import dataclass, field

SEAL_CHEST_IDS = ("relic_1", "relic_3", "relic_7")
OPTIONAL_CHEST_IDS = ("relic_2", "relic_4", "relic_5", "relic_6", "relic_8")
RUNE_ORDER = ("ember", "tide", "verdant")

CHEST_KIND = {
    **{chest_id: "seal" for chest_id in SEAL_CHEST_IDS},
    **{chest_id: "cache" for chest_id in OPTIONAL_CHEST_IDS},
}


@dataclass
class QuestProgress:
    """Tracks mandatory seals, optional treasure, rune puzzle, and final boss."""

    collected_chests: set[str] = field(default_factory=set)
    collected_seals: set[str] = field(default_factory=set)
    collected_caches: set[str] = field(default_factory=set)
    rune_progress: int = 0
    puzzle_solved: bool = False
    boss_spawned: bool = False
    boss_defeated: bool = False

    @property
    def seal_count(self) -> int:
        return len(self.collected_seals)

    @property
    def cache_count(self) -> int:
        return len(self.collected_caches)

    @property
    def total_chests(self) -> int:
        return len(self.collected_chests)

    @property
    def next_rune(self) -> str | None:
        if self.puzzle_solved or self.rune_progress >= len(RUNE_ORDER):
            return None
        return RUNE_ORDER[self.rune_progress]

    @property
    def boss_unlocked(self) -> bool:
        return self.puzzle_solved and self.seal_count == len(SEAL_CHEST_IDS)

    @property
    def can_exit(self) -> bool:
        return self.boss_unlocked and self.boss_defeated

    def collect_chest(self, chest_id: str) -> str | None:
        """Register a chest once and return ``seal`` or ``cache``."""
        kind = CHEST_KIND.get(chest_id)
        if kind is None or chest_id in self.collected_chests:
            return None
        self.collected_chests.add(chest_id)
        if kind == "seal":
            self.collected_seals.add(chest_id)
        else:
            self.collected_caches.add(chest_id)
        return kind

    def activate_rune(self, rune_id: str) -> str:
        """Apply the rune sequence.

        Returns one of: ``locked``, ``already_solved``, ``advanced``,
        ``solved``, or ``wrong_order``. A wrong rune resets progress to zero.
        """
        if self.seal_count < len(SEAL_CHEST_IDS):
            return "locked"
        if self.puzzle_solved:
            return "already_solved"
        expected = RUNE_ORDER[self.rune_progress]
        if rune_id != expected:
            self.rune_progress = 0
            return "wrong_order"
        self.rune_progress += 1
        if self.rune_progress >= len(RUNE_ORDER):
            self.puzzle_solved = True
            self.boss_spawned = True
            return "solved"
        return "advanced"

    def defeat_boss(self) -> bool:
        if not self.boss_unlocked or self.boss_defeated:
            return False
        self.boss_defeated = True
        return True

    def gate_status(self) -> str:
        if self.seal_count < len(SEAL_CHEST_IDS):
            return f"Find {len(SEAL_CHEST_IDS) - self.seal_count} more Ancient Seal(s)."
        if not self.puzzle_solved:
            return f"Activate the rune sequence ({self.rune_progress}/3)."
        if not self.boss_defeated:
            return "Defeat the Vault Guardian first."
        return "The exit is open."
