"""Timing helpers for readable, frame-accurate sword attacks."""
from __future__ import annotations

ATTACK_FRAME_DURATIONS = (0.13, 0.10, 0.08, 0.06, 0.10, 0.13)
ATTACK_DURATION = sum(ATTACK_FRAME_DURATIONS)
ATTACK_COOLDOWN = 0.84
ATTACK_IMPACT_TIME = sum(ATTACK_FRAME_DURATIONS[:3])


def animation_frame_index(elapsed: float, frame_count: int, duration: float = ATTACK_DURATION) -> int:
    """Return the attack frame using deliberate, non-uniform frame timing."""
    if frame_count <= 1 or duration <= 0:
        return 0
    times = ATTACK_FRAME_DURATIONS
    if frame_count != len(times):
        step = duration / frame_count
        return min(frame_count - 1, max(0, int(max(0.0, elapsed) / step)))
    t = max(0.0, min(duration - 1e-9, elapsed))
    cursor = 0.0
    for index, frame_duration in enumerate(times):
        cursor += frame_duration
        if t < cursor:
            return index
    return frame_count - 1


def attack_phase(elapsed: float) -> str:
    """Human-readable phase for tests, debug overlays, and future sound cues."""
    index = animation_frame_index(elapsed, len(ATTACK_FRAME_DURATIONS))
    return ("ANTICIPATION", "PREPARE", "SWING", "IMPACT", "FOLLOW_THROUGH", "RECOVERY")[index]


def should_apply_attack_hit(elapsed: float, already_hit: bool) -> bool:
    return not already_hit and elapsed >= ATTACK_IMPACT_TIME


def slash_progress(elapsed: float) -> float:
    """0 before swing, 0..1 through the blade arc, then clamped at 1."""
    start, end = 0.22, 0.47
    if elapsed <= start:
        return 0.0
    if elapsed >= end:
        return 1.0
    return (elapsed - start) / (end - start)
