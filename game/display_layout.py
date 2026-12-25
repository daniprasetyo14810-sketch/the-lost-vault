"""Resolution-independent presentation helpers for The Lost Vault."""
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Viewport:
    x: int
    y: int
    width: int
    height: int
    scale: float


def fit_viewport(logical_size: tuple[int, int], target_size: tuple[int, int]) -> Viewport:
    """Fit a logical canvas inside a window without cropping or distortion."""
    logical_w, logical_h = logical_size
    target_w, target_h = target_size
    if min(logical_w, logical_h, target_w, target_h) <= 0:
        raise ValueError("Display dimensions must be positive")

    scale = min(target_w / logical_w, target_h / logical_h)
    width = max(1, round(logical_w * scale))
    height = max(1, round(logical_h * scale))
    x = (target_w - width) // 2
    y = (target_h - height) // 2
    return Viewport(x=x, y=y, width=width, height=height, scale=scale)


def choose_display_mode(
    logical_size: tuple[int, int],
    desktop_size: tuple[int, int],
    margin: tuple[int, int] = (40, 72),
) -> tuple[str, tuple[int, int]]:
    """Choose fullscreen on small desktops, otherwise a native-size window.

    Returns ("fullscreen" | "windowed", window_size).  Fullscreen uses the
    desktop dimensions and lets fit_viewport letterbox the logical canvas.
    """
    logical_w, logical_h = logical_size
    desktop_w, desktop_h = desktop_size
    if desktop_w <= 0 or desktop_h <= 0:
        return "windowed", logical_size

    margin_w, margin_h = margin
    if desktop_w < logical_w + margin_w or desktop_h < logical_h + margin_h:
        return "fullscreen", (desktop_w, desktop_h)

    return "windowed", logical_size


def fit_windowed_size(
    logical_size: tuple[int, int],
    desktop_size: tuple[int, int],
    margin: tuple[int, int] = (40, 72),
) -> tuple[int, int]:
    """Return a window size that fits the desktop including title-bar margin."""
    logical_w, logical_h = logical_size
    desktop_w, desktop_h = desktop_size
    margin_w, margin_h = margin
    available_w = max(1, desktop_w - margin_w)
    available_h = max(1, desktop_h - margin_h)
    scale = min(1.0, available_w / logical_w, available_h / logical_h)
    return max(1, round(logical_w * scale)), max(1, round(logical_h * scale))
