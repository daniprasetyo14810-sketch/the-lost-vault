"""Mamdani fuzzy controller for The Lost Vault.

Inputs (0..100): health, energy, danger.
Output (0..100): recovery_priority.
The rule base contains all 3x3x3 = 27 linguistic combinations.
No external fuzzy-logic library is required.
"""
from __future__ import annotations

from dataclasses import dataclass
from itertools import product
from typing import Dict, Tuple

LABELS = ("low", "medium", "high")


def trimf(x: float, a: float, b: float, c: float) -> float:
    """Triangular membership function, including degenerate shoulders."""
    if x < a or x > c:
        return 0.0
    if a == b and x <= b:
        left = 1.0
    elif x == b:
        left = 1.0
    elif b == a:
        left = 1.0
    else:
        left = (x - a) / (b - a)
    if b == c and x >= b:
        right = 1.0
    elif x == b:
        right = 1.0
    elif c == b:
        right = 1.0
    else:
        right = (c - x) / (c - b)
    return max(0.0, min(1.0, left, right))


def trapmf(x: float, a: float, b: float, c: float, d: float) -> float:
    """Trapezoidal membership function with shoulder support."""
    if x < a or x > d:
        return 0.0
    if b <= x <= c:
        return 1.0
    if x < b:
        return 1.0 if a == b else max(0.0, (x - a) / (b - a))
    return 1.0 if c == d else max(0.0, (d - x) / (d - c))


def input_memberships(value: float, variable: str) -> Dict[str, float]:
    value = max(0.0, min(100.0, float(value)))
    if variable in ("health", "energy"):
        return {
            "low": trapmf(value, 0, 0, 20, 45),
            "medium": trimf(value, 25, 50, 75),
            "high": trapmf(value, 55, 80, 100, 100),
        }
    if variable == "danger":
        return {
            "low": trapmf(value, 0, 0, 15, 40),
            "medium": trimf(value, 25, 50, 75),
            "high": trapmf(value, 60, 80, 100, 100),
        }
    raise ValueError(f"Unknown fuzzy input variable: {variable}")


def output_membership(value: float, label: str) -> float:
    if label == "low":
        return trapmf(value, 0, 0, 20, 45)
    if label == "medium":
        return trimf(value, 25, 50, 75)
    if label == "high":
        return trapmf(value, 55, 80, 100, 100)
    raise ValueError(f"Unknown output label: {label}")


def consequent_for(health_label: str, energy_label: str, danger_label: str) -> str:
    """Complete rule policy: low resources => high recovery priority.

    If neither resource is low, medium resource or high danger gives medium
    priority. Only high resources in a low/medium-safe environment give low.
    """
    if health_label == "low" or energy_label == "low":
        return "high"
    if health_label == "medium" or energy_label == "medium" or danger_label == "high":
        return "medium"
    return "low"


RULES: Tuple[Tuple[str, str, str, str], ...] = tuple(
    (h, e, d, consequent_for(h, e, d))
    for h, e, d in product(LABELS, repeat=3)
)


@dataclass(frozen=True)
class FuzzyResult:
    recovery_priority: float
    label: str
    health_memberships: Dict[str, float]
    energy_memberships: Dict[str, float]
    danger_memberships: Dict[str, float]
    fired_rules: int


class FuzzyController:
    """Mamdani min-max inference with centroid defuzzification."""

    def __init__(self, resolution: float = 1.0) -> None:
        if resolution <= 0:
            raise ValueError("resolution must be positive")
        self.resolution = float(resolution)
        self.rules = RULES

    def evaluate(self, health: float, energy: float, danger: float) -> FuzzyResult:
        hm = input_memberships(health, "health")
        em = input_memberships(energy, "energy")
        dm = input_memberships(danger, "danger")
        aggregate = {label: 0.0 for label in LABELS}
        fired = 0
        for h_label, e_label, d_label, consequent in self.rules:
            strength = min(hm[h_label], em[e_label], dm[d_label])
            if strength > 0.0:
                fired += 1
                aggregate[consequent] = max(aggregate[consequent], strength)

        numerator = 0.0
        denominator = 0.0
        steps = int(round(100.0 / self.resolution))
        for idx in range(steps + 1):
            x = min(100.0, idx * self.resolution)
            mu = max(
                min(aggregate[label], output_membership(x, label))
                for label in LABELS
            )
            numerator += x * mu
            denominator += mu
        priority = numerator / denominator if denominator else 0.0
        label = "LOW" if priority < 40 else "MEDIUM" if priority < 67 else "HIGH"
        return FuzzyResult(
            recovery_priority=round(priority, 4),
            label=label,
            health_memberships=hm,
            energy_memberships=em,
            danger_memberships=dm,
            fired_rules=fired,
        )


def membership_curve(variable: str, label: str, value: float) -> float:
    if variable in ("health", "energy", "danger"):
        return input_memberships(value, variable)[label]
    if variable == "recovery_priority":
        return output_membership(value, label)
    raise ValueError(variable)
