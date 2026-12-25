"""Run repeatable A* experiments for The Lost Vault: Shattered Seal map (v3.3.1).

Usage from the project root:
    py experiments/pathfinding_experiment.py

The script measures each start-to-objective search 10 times and writes a CSV
summary to results/pathfinding_experiment_v3_3_1.csv.
"""
from __future__ import annotations

import csv
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from ai.pathfinding import astar_to_any_goal
from systems.world import (
    ENEMY_SPAWNS, EXIT_APPROACH_CELL, MAP_HEIGHT, MAP_WIDTH, PILLAR_CELLS,
    RUBBLE_CELLS, cell_base_cost, START_CELL, TRAP_CELLS, TREASURES, build_world,
)

REPEATS = 10


def build_navigation_data():
    tiles, room_ids, _ = build_world()
    blocked = set(PILLAR_CELLS)
    blocked.update(cell for _, _, cell in TREASURES)  # unopened chests are solid
    blocked.update(cell for _, _, _, cell in ENEMY_SPAWNS)
    for y in range(MAP_HEIGHT):
        for x in range(MAP_WIDTH):
            if tiles[y][x] == "wall":
                blocked.add((x, y))

    costs = {}
    for y in range(MAP_HEIGHT):
        for x in range(MAP_WIDTH):
            cell = (x, y)
            if tiles[y][x] == "wall":
                continue
            costs[cell] = cell_base_cost(cell, room_ids[y][x])
    blocked.discard(START_CELL)
    return tiles, blocked, costs


def approach_cells(chest_cell, blocked):
    x, y = chest_cell
    candidates = [(x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)]
    return [
        cell for cell in candidates
        if 0 <= cell[0] < MAP_WIDTH
        and 0 <= cell[1] < MAP_HEIGHT
        and cell not in blocked
    ]


def main():
    tiles, blocked, costs = build_navigation_data()
    scenarios = []
    for chest_id, name, cell in TREASURES:
        scenarios.append((f"START->{chest_id}", START_CELL, approach_cells(cell, blocked), name))
    scenarios.append(("START->EXIT", START_CELL, [EXIT_APPROACH_CELL], "Exit Gate"))

    output = PROJECT_ROOT / "results" / "pathfinding_experiment_v3_3_1.csv"
    output.parent.mkdir(parents=True, exist_ok=True)
    rows = []

    for scenario_id, start, goals, label in scenarios:
        results = [
            astar_to_any_goal(tiles, start, goals, blocked_cells=blocked, cell_costs=costs)
            for _ in range(REPEATS)
        ]
        best = next((result for result in results if result.found), None)
        if best is None:
            rows.append({
                "scenario": scenario_id, "objective": label, "start": str(start),
                "goal": "", "success": False, "steps": "", "total_cost": "",
                "expanded_nodes_avg": "", "execution_time_avg_ms": "",
                "execution_time_min_ms": "", "execution_time_max_ms": "",
                "repeats": REPEATS, "path": "",
            })
            continue

        times = [result.elapsed_ms for result in results if result.found]
        expanded_values = [result.expanded_nodes for result in results if result.found]
        rows.append({
            "scenario": scenario_id,
            "objective": label,
            "start": str(start),
            "goal": str(best.goal),
            "success": True,
            "steps": len(best.path) - 1,
            "total_cost": round(best.cost, 3),
            "expanded_nodes_avg": round(sum(expanded_values) / len(expanded_values), 2),
            "execution_time_avg_ms": round(sum(times) / len(times), 5),
            "execution_time_min_ms": round(min(times), 5),
            "execution_time_max_ms": round(max(times), 5),
            "repeats": REPEATS,
            "path": " -> ".join(f"({x},{y})" for x, y in best.path),
        })

    fieldnames = list(rows[0].keys())
    with output.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)

    print("=== THE LOST VAULT: SHATTERED SEAL A* EXPERIMENT v3.3.1 ===")
    print(f"Scenarios: {len(scenarios)} | Repeats per scenario: {REPEATS}")
    for row in rows:
        print(
            f"{row['scenario']:18} success={row['success']} "
            f"steps={row['steps']} cost={row['total_cost']} "
            f"expanded={row['expanded_nodes_avg']} "
            f"avg_ms={row['execution_time_avg_ms']}"
        )
    print(f"CSV saved to: {output.relative_to(PROJECT_ROOT)}")


if __name__ == "__main__":
    main()
