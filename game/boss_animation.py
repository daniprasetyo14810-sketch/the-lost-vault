"""Deterministic animation-state helpers for the Vault Guardian."""
from __future__ import annotations

BOSS_WINDUP_DURATION = 0.72
BOSS_RECOVERY_DURATION = 0.46
BOSS_DEATH_DURATION = 1.35


def boss_animation_action(state: str, dead: bool = False) -> str:
    """Map combat state to an available directional sprite-sheet action."""
    if dead or state == "DEATH":
        return "death"
    if state == "HURT":
        return "hurt"
    if state == "WINDUP":
        return "attack"
    if state in ("CHASE", "PATROL"):
        return "walk"
    return "idle"


def boss_frame_index(
    action: str,
    elapsed: float,
    frame_count: int,
    *,
    windup_remaining: float | None = None,
    windup_duration: float = BOSS_WINDUP_DURATION,
) -> int:
    """Return a clamped frame index; the boss attack is played once per wind-up."""
    if frame_count <= 1:
        return 0
    if action == "attack" and windup_remaining is not None:
        progress = 1.0 - max(0.0, min(1.0, windup_remaining / max(0.001, windup_duration)))
        return min(frame_count - 1, int(progress * frame_count))
    fps = {"idle": 4.0, "walk": 7.0, "hurt": 10.0, "death": 5.0}.get(action, 6.0)
    raw_index = max(0, int(max(0.0, elapsed) * fps))
    if action in ("idle", "walk"):
        return raw_index % frame_count
    return min(frame_count - 1, raw_index)
