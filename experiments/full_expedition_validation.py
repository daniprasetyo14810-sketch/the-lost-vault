"""Deterministic route/quest validation for The Lost Vault: Shattered Seal.

This validates AI planning and quest-state progression without launching Pygame.
It DOES NOT simulate real-time player movement, enemy combat, damage, animation,
or user input. Those require a Windows manual playthrough.

Run from the project root:
    py experiments/full_expedition_validation.py

Outputs:
    results/final_validation/ai_expedition_runs.csv
    results/final_validation/ai_expedition_summary.csv
"""
from __future__ import annotations

import csv
import math
import statistics
import sys
from pathlib import Path
from time import perf_counter

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from ai.agent import IntelligentAgent, build_tour_problem
from ai.genetic_algorithm import GAConfig
from ai.fuzzy_logic import FuzzyController
from ai.pathfinding import astar_to_any_goal
from systems.quest_system import QuestProgress, SEAL_CHEST_IDS, OPTIONAL_CHEST_IDS, RUNE_ORDER
from systems.world import (
    BOSS_CELL, ENEMY_SPAWNS, EXIT_APPROACH_CELL, HEALING_CELL, MAP_HEIGHT,
    MAP_WIDTH, PILLAR_CELLS, RUBBLE_CELLS, cell_base_cost, RUNE_SHRINES, START_CELL,
    TRAP_CELLS, TREASURES, build_world,
)

SEEDS = (11, 22, 33, 44, 55)
GA_CONFIG = GAConfig(40, 75, 0.90, 0.16, 3, 4)


def build_navigation_data(opened_chests: set[str] | None = None):
    opened_chests = opened_chests or set()
    tiles, room_ids, _ = build_world()
    blocked = set(PILLAR_CELLS)
    blocked.update(cell for chest_id, _, cell in TREASURES if chest_id not in opened_chests)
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


def adjacent_walkable_cells(cell, tiles, blocked):
    x, y = cell
    cells = [(x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)]
    return [
        c for c in cells
        if 0 <= c[0] < MAP_WIDTH and 0 <= c[1] < MAP_HEIGHT
        and c not in blocked and tiles[c[1]][c[0]] != "wall"
    ]


def make_tour_problem(start, blocked, costs, tiles):
    remaining = [(chest_id, cell) for chest_id, _name, cell in TREASURES]
    return build_tour_problem(
        tiles, start, remaining, EXIT_APPROACH_CELL, HEALING_CELL,
        blocked_cells=blocked, cell_costs=costs,
    )


def route_leg(start, goals, opened_chests):
    tiles, blocked, costs = build_navigation_data(opened_chests)
    result = astar_to_any_goal(
        tiles, start, goals, blocked_cells=blocked, cell_costs=costs,
    )
    if not result.found:
        raise RuntimeError(f"No A* path from {start} to any of {goals}")
    return result


def simulate_planning_run(seed: int, scenario: str, health: float, energy: float, danger: float):
    """Plan all objective legs and advance pure quest state; no combat simulation."""
    started = perf_counter()
    quest = QuestProgress()
    opened: set[str] = set()
    current = START_CELL
    fuzzy = FuzzyController().evaluate(health, energy, danger)
    include_recovery = fuzzy.recovery_priority >= 66.0

    tiles, blocked, costs = build_navigation_data(opened)
    problem = make_tour_problem(current, blocked, costs, tiles)
    agent = IntelligentAgent(GA_CONFIG)
    ga = agent.optimize_tour(problem, seed=seed, include_recovery=include_recovery)
    route_ids = [problem.node_names[idx] for idx in ga.route]

    total_steps = 0
    total_cost = 0.0
    expanded_nodes = 0
    path_legs = 0
    leg_rows = []

    def add_leg(label, result):
        nonlocal total_steps, total_cost, expanded_nodes, path_legs, current
        steps = max(0, len(result.path) - 1)
        total_steps += steps
        total_cost += result.cost
        expanded_nodes += result.expanded_nodes
        path_legs += 1
        current = result.goal
        leg_rows.append({
            "leg": label,
            "start": str(result.path[0]),
            "goal": str(result.goal),
            "steps": steps,
            "weighted_cost": round(result.cost, 3),
            "expanded_nodes": result.expanded_nodes,
            "astar_time_ms": round(result.elapsed_ms, 5),
        })

    if include_recovery:
        recovery = route_leg(current, [HEALING_CELL], opened)
        add_leg("SANCTUARY", recovery)

    chest_lookup = {chest_id: cell for chest_id, _name, cell in TREASURES}
    for chest_id in route_ids:
        cell = chest_lookup[chest_id]
        tiles, blocked, _costs = build_navigation_data(opened)
        goals = adjacent_walkable_cells(cell, tiles, blocked)
        result = route_leg(current, goals, opened)
        add_leg(chest_id, result)
        kind = quest.collect_chest(chest_id)
        if kind is None:
            raise RuntimeError(f"Quest rejected chest {chest_id}")
        opened.add(chest_id)

    # Validate the mandatory progression through the ordered rune shrines.
    for rune_id, rune_name, rune_cell in RUNE_SHRINES:
        result = route_leg(current, [rune_cell], opened)
        add_leg(rune_id.upper() + "_RUNE", result)
        outcome = quest.activate_rune(rune_id)
        if outcome not in ("advanced", "solved"):
            raise RuntimeError(f"Rune {rune_name} returned unexpected outcome: {outcome}")

    # The boss arena route is validated to an adjacent walkable cell.
    tiles, blocked, _costs = build_navigation_data(opened)
    boss_goals = adjacent_walkable_cells(BOSS_CELL, tiles, blocked)
    boss_result = route_leg(current, boss_goals, opened)
    add_leg("VAULT_GUARDIAN_APPROACH", boss_result)

    if not quest.boss_unlocked:
        raise RuntimeError("Boss unlock conditions were not satisfied")
    if not quest.defeat_boss():
        raise RuntimeError("Quest system rejected boss defeat after puzzle completion")

    exit_result = route_leg(current, [EXIT_APPROACH_CELL], opened)
    add_leg("FINAL_EXIT_APPROACH", exit_result)
    if not quest.can_exit:
        raise RuntimeError("Exit condition not satisfied after boss defeat")

    elapsed_ms = (perf_counter() - started) * 1000.0
    expected_chests = set(SEAL_CHEST_IDS) | set(OPTIONAL_CHEST_IDS)
    if quest.collected_chests != expected_chests:
        raise RuntimeError("Not all 8 chests were recorded in quest state")
    if quest.rune_progress != len(RUNE_ORDER) or not quest.puzzle_solved:
        raise RuntimeError("Rune puzzle did not reach solved state")

    return {
        "scenario": scenario,
        "seed": seed,
        "recovery_priority": round(fuzzy.recovery_priority, 4),
        "recovery_label": fuzzy.label,
        "recovery_included": include_recovery,
        "ga_route_cost": round(ga.best_cost, 3),
        "ga_evaluations": ga.evaluations,
        "ga_time_ms": round(ga.elapsed_ms, 5),
        "target_order": " > ".join(route_ids),
        "chests_collected": len(quest.collected_chests),
        "seals_collected": quest.seal_count,
        "caches_collected": quest.cache_count,
        "runes_solved": quest.rune_progress,
        "boss_unlock": quest.boss_unlocked,
        "boss_defeated_state": quest.boss_defeated,
        "exit_unlocked": quest.can_exit,
        "path_legs": path_legs,
        "total_steps": total_steps,
        "total_weighted_cost": round(total_cost, 3),
        "total_expanded_nodes": expanded_nodes,
        "planner_elapsed_ms": round(elapsed_ms, 5),
        "planning_validation": "PASS",
        "leg_details": leg_rows,
    }


def main():
    cases = (
        ("NORMAL_RESOURCES", 100, 100, 5),
        ("CRITICAL_RESOURCES", 20, 20, 15),
    )
    runs = []
    details = []
    for scenario, health, energy, danger in cases:
        for seed in SEEDS:
            row = simulate_planning_run(seed, scenario, health, energy, danger)
            runs.append({k: v for k, v in row.items() if k != "leg_details"})
            for leg in row["leg_details"]:
                details.append({"scenario": scenario, "seed": seed, **leg})

    out = ROOT / "results" / "final_validation"
    out.mkdir(parents=True, exist_ok=True)
    def write_csv(path, rows):
        with path.open("w", newline="", encoding="utf-8-sig") as handle:
            writer = csv.DictWriter(handle, fieldnames=list(rows[0].keys()))
            writer.writeheader()
            writer.writerows(rows)

    write_csv(out / "ai_expedition_runs.csv", runs)
    write_csv(out / "ai_expedition_legs.csv", details)
    summary = []
    for scenario, *_ in cases:
        subset = [r for r in runs if r["scenario"] == scenario]
        summary.append({
            "scenario": scenario,
            "runs": len(subset),
            "planning_passes": sum(r["planning_validation"] == "PASS" for r in subset),
            "mean_ga_route_cost": round(statistics.mean(r["ga_route_cost"] for r in subset), 3),
            "mean_weighted_path_cost": round(statistics.mean(r["total_weighted_cost"] for r in subset), 3),
            "mean_path_steps": round(statistics.mean(r["total_steps"] for r in subset), 2),
            "mean_expanded_nodes": round(statistics.mean(r["total_expanded_nodes"] for r in subset), 2),
            "mean_planner_time_ms": round(statistics.mean(r["planner_elapsed_ms"] for r in subset), 5),
            "recovery_runs": sum(bool(r["recovery_included"]) for r in subset),
        })
    write_csv(out / "ai_expedition_summary.csv", summary)

    print("=== FULL EXPEDITION PLANNING VALIDATION ===")
    print("Scope: GA chest ordering + sequential A* legs + rune order + boss approach + exit approach")
    print("Note: no real-time Pygame movement, combat, or damage simulation")
    for row in summary:
        print(row)
    print(f"Runs: {len(runs)} | Leg records: {len(details)}")
    print(f"Results: {out.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
