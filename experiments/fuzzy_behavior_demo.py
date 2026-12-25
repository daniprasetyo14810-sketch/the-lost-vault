"""Demonstrate that fuzzy input changes the agent's first planned action."""
from __future__ import annotations

import csv
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from ai.agent import IntelligentAgent
from experiments.common import create_static_tour_problem
from ai.genetic_algorithm import GAConfig


def main() -> None:
    problem = create_static_tour_problem()
    agent = IntelligentAgent(GAConfig(50, 110, .9, .16, 3, 4))
    scenarios = [
        ("SAFE_RESOURCES", 100, 100, 0),
        ("LOW_ENERGY", 100, 20, 15),
        ("LOW_HEALTH", 20, 100, 15),
        ("HIGH_DANGER", 100, 100, 100),
    ]
    rows = []
    for idx, (name, health, energy, danger) in enumerate(scenarios, start=1):
        fuzzy = agent.assess(health, energy, danger)
        include_recovery = fuzzy.recovery_priority >= 66.0
        route = agent.optimize_tour(problem, seed=100 + idx, include_recovery=include_recovery)
        first_action = "HEALING ROOM" if include_recovery else problem.node_names[route.route[0]]
        rows.append({
            "scenario": name,
            "health": health,
            "energy": energy,
            "danger": danger,
            "fuzzy_priority": round(fuzzy.recovery_priority, 4),
            "fuzzy_label": fuzzy.label,
            "recovery_waypoint_in_fitness": include_recovery,
            "first_agent_action": first_action,
            "ga_treasure_order": " > ".join(problem.node_names[i] for i in route.route),
            "ga_route_cost": round(route.best_cost, 4),
        })

    output = ROOT / "results" / "fuzzy" / "fuzzy_behavior_comparison.csv"
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)

    print("=== FUZZY BEHAVIOR COMPARISON ===")
    for row in rows:
        print(f"{row['scenario']:16} priority={row['fuzzy_priority']:6.2f} "
              f"label={row['fuzzy_label']:6} first_action={row['first_agent_action']}")
    print(f"CSV saved: {output.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
