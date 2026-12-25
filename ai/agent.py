"""High-level Intelligent Agent helpers shared by gameplay and experiments."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Mapping, Sequence

from ai.fuzzy_logic import FuzzyController, FuzzyResult
from ai.genetic_algorithm import GAConfig, GAResult, genetic_optimize_route
from ai.pathfinding import astar_to_any_goal

Cell = tuple[int, int]


@dataclass(frozen=True)
class TourProblem:
    node_names: tuple[str, ...]
    distance_matrix: tuple[tuple[float, ...], ...]
    target_node_indices: tuple[int, ...]
    exit_index: int
    healing_index: int


def adjacent_walkable_cells(
    cell: Cell,
    tiles: Sequence[Sequence[str]],
    blocked_cells: set[Cell],
) -> list[Cell]:
    x, y = cell
    result = []
    for candidate in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)):
        cx, cy = candidate
        if 0 <= cy < len(tiles) and 0 <= cx < len(tiles[cy]):
            if candidate not in blocked_cells and tiles[cy][cx] != "wall":
                result.append(candidate)
    return result


def build_tour_problem(
    tiles: Sequence[Sequence[str]],
    current_cell: Cell,
    treasure_cells: Sequence[tuple[str, Cell]],
    exit_cell: Cell,
    healing_cell: Cell,
    *,
    blocked_cells: set[Cell],
    cell_costs: Mapping[Cell, float],
) -> TourProblem:
    """Build an A*-derived pairwise cost matrix for GA tour optimization.

    Every treasure is represented by its walkable approach cells, not the
    chest's occupied cell. Pairwise distances are minimum weighted A* costs.
    """
    names = ["CURRENT"]
    positions: list[list[Cell]] = [[current_cell]]
    target_indices: list[int] = []

    for treasure_id, treasure_cell in treasure_cells:
        approach = adjacent_walkable_cells(treasure_cell, tiles, blocked_cells)
        if not approach:
            raise ValueError(f"Treasure {treasure_id} has no walkable approach cell")
        target_indices.append(len(names))
        names.append(treasure_id)
        positions.append(approach)

    exit_index = len(names)
    names.append("EXIT")
    positions.append([exit_cell])
    healing_index = len(names)
    names.append("HEALING")
    positions.append([healing_cell])

    size = len(names)
    matrix = [[0.0 if i == j else float("inf") for j in range(size)] for i in range(size)]
    for source_index in range(size):
        for target_index in range(size):
            if source_index == target_index:
                continue
            best = float("inf")
            for source in positions[source_index]:
                # Current cell is allowed as a start even if a dynamic object
                # has just moved over it; A* itself permits leaving its start.
                result = astar_to_any_goal(
                    tiles, source, positions[target_index],
                    blocked_cells=blocked_cells, cell_costs=cell_costs,
                )
                if result.found and result.cost < best:
                    best = result.cost
            matrix[source_index][target_index] = best

    return TourProblem(
        node_names=tuple(names),
        distance_matrix=tuple(tuple(row) for row in matrix),
        target_node_indices=tuple(target_indices),
        exit_index=exit_index,
        healing_index=healing_index,
    )


class IntelligentAgent:
    """Combines fuzzy assessment with a GA-optimized treasure tour."""

    def __init__(self, ga_config: GAConfig | None = None) -> None:
        self.fuzzy = FuzzyController()
        self.ga_config = ga_config or GAConfig()
        self.last_fuzzy_result: FuzzyResult | None = None
        self.last_ga_result: GAResult | None = None

    def assess(self, health: float, energy: float, danger: float) -> FuzzyResult:
        self.last_fuzzy_result = self.fuzzy.evaluate(health, energy, danger)
        return self.last_fuzzy_result

    def optimize_tour(
        self,
        problem: TourProblem,
        *,
        seed: int = 42,
        include_recovery: bool = False,
    ) -> GAResult:
        self.last_ga_result = genetic_optimize_route(
            problem.target_node_indices,
            problem.distance_matrix,
            exit_index=problem.exit_index,
            recovery_index=problem.healing_index,
            include_recovery=include_recovery,
            config=self.ga_config,
            seed=seed,
        )
        return self.last_ga_result
