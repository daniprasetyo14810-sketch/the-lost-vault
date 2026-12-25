"""Small presentation-only effects for quest and boss feedback."""
from __future__ import annotations

from dataclasses import dataclass


@dataclass
class QuestBurst:
    position: tuple[int, int]
    color: tuple[int, int, int]
    label: str
    elapsed: float = 0.0
    duration: float = 1.35

    @property
    def progress(self) -> float:
        return max(0.0, min(1.0, self.elapsed / max(0.001, self.duration)))

    @property
    def alive(self) -> bool:
        return self.elapsed < self.duration

    def update(self, dt: float) -> None:
        self.elapsed = min(self.duration, self.elapsed + max(0.0, dt))


def burst_ring_radius(progress: float) -> int:
    """Expanding ring radius used by the presentation layer."""
    p = max(0.0, min(1.0, progress))
    return int(12 + 74 * p)


def burst_alpha(progress: float) -> int:
    """Fade effects smoothly while keeping the pickup flash readable."""
    p = max(0.0, min(1.0, progress))
    return int(255 * (1.0 - p) ** 1.25)
