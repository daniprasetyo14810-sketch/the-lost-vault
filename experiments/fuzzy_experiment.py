"""Fuzzy Logic boundary and combination experiments.

Run from the project root:
    py experiments/fuzzy_experiment.py
Outputs CSV and membership-function plot to results/fuzzy/ and docs/.
"""
from __future__ import annotations

import csv
import itertools
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from ai.fuzzy_logic import FuzzyController, membership_curve


def main() -> None:
    controller = FuzzyController()
    cases = list(itertools.product((0, 50, 100), repeat=3))
    # Add explicit transition/boundary scenarios to avoid testing only centers.
    cases.extend([
        (20, 20, 20), (45, 45, 45), (55, 55, 60),
        (25, 80, 100), (80, 25, 100), (100, 100, 0),
        (30, 70, 90), (70, 30, 10),
    ])
    rows = []
    for health, energy, danger in cases:
        result = controller.evaluate(health, energy, danger)
        rows.append({
            "health": health,
            "energy": energy,
            "danger": danger,
            "health_low_mu": round(result.health_memberships["low"], 4),
            "energy_low_mu": round(result.energy_memberships["low"], 4),
            "danger_high_mu": round(result.danger_memberships["high"], 4),
            "recovery_priority": round(result.recovery_priority, 4),
            "priority_label": result.label,
            "fired_rules": result.fired_rules,
        })

    output_dir = ROOT / "results" / "fuzzy"
    output_dir.mkdir(parents=True, exist_ok=True)
    output_csv = output_dir / "fuzzy_input_experiments.csv"
    with output_csv.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)

    try:
        import matplotlib.pyplot as plt
        x_values = list(range(101))
        fig, axes = plt.subplots(1, 4, figsize=(15, 3.6))
        definitions = [
            ("health", "Health"), ("energy", "Energy"),
            ("danger", "Danger"), ("recovery_priority", "Recovery Priority"),
        ]
        colors = {"low": "#4C78A8", "medium": "#F2CF5B", "high": "#E45756"}
        for axis, (variable, title) in zip(axes, definitions):
            for label in ("low", "medium", "high"):
                values = [membership_curve(variable, label, x) for x in x_values]
                axis.plot(x_values, values, label=label.title(), color=colors[label], linewidth=2)
            axis.set_title(title)
            axis.set_xlim(0, 100)
            axis.set_ylim(0, 1.05)
            axis.set_xlabel("Value")
            axis.set_ylabel("Membership")
            axis.grid(alpha=0.25)
        axes[-1].legend(loc="best", fontsize=8)
        fig.suptitle("The Lost Vault: Shattered Seal – Mamdani Fuzzy Membership Functions")
        fig.tight_layout()
        plot_path = ROOT / "docs" / "fuzzy_membership_functions.png"
        plot_path.parent.mkdir(parents=True, exist_ok=True)
        fig.savefig(plot_path, dpi=170, bbox_inches="tight")
        plt.close(fig)
        print(f"Membership graph saved: {plot_path.relative_to(ROOT)}")
    except ImportError:
        print("matplotlib is not installed; CSV was created, graph skipped.")

    print("=== FUZZY EXPERIMENT ===")
    print(f"Cases tested: {len(rows)} (27 rule-center combinations + boundary cases)")
    print(f"Rules available: {len(controller.rules)}")
    print(f"CSV saved: {output_csv.relative_to(ROOT)}")
    for row in rows[-8:]:
        print(row)


if __name__ == "__main__":
    main()
