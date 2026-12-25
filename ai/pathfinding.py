"""Weighted A* pathfinding for The Lost Vault.

The module is deliberately independent from Pygame so it can be tested with
plain Python. Movement is four-directional. The cost of entering a cell is
charged when that cell is added to a path.
"""
from __future__ import annotations

from dataclasses import dataclass
from heapq import heappop, heappush
from itertools import count
from math import inf
from time import perf_counter
from typing import Iterable, Mapping, Sequence

Cell = tuple[int, int]


@dataclass(frozen=True)
class PathResult:
    """Result returned by A*.

    `path` includes both start and goal. `expanded_nodes` counts valid nodes
    removed from the priority queue, including the goal node when reached.
    """

    path: list[Cell]
    cost: float
    expanded_nodes: int
    elapsed_ms: float
    goal: Cell | None

    @property
    def found(self) -> bool:
        return bool(self.path) and self.goal is not None


def _valid_cell(tiles: Sequence[Sequence[str]], cell: Cell) -> bool:
    x, y = cell
    return 0 <= y < len(tiles) and 0 <= x < len(tiles[y])


def _reconstruct_path(came_from: dict[Cell, Cell], current: Cell) -> list[Cell]:
    path = [current]
    while current in came_from:
        current = came_from[current]
        path.append(current)
    path.reverse()
    return path


def astar_to_any_goal(
    tiles: Sequence[Sequence[str]],
    start: Cell,
    goals: Iterable[Cell],
    *,
    blocked_cells: Iterable[Cell] | None = None,
    cell_costs: Mapping[Cell, float] | None = None,
) -> PathResult:
    """Find the lowest-cost path from `start` to any reachable goal.

    `tiles` contains `wall` for impassable cells; other tile strings are
    traversable unless included in `blocked_cells`. `cell_costs` specifies
    the cost of entering a cell and defaults to 1.0.
    """
    started = perf_counter()
    if not _valid_cell(tiles, start):
        return PathResult([], inf, 0, (perf_counter() - started) * 1000, None)

    blocked = set(blocked_cells or ())
    blocked.discard(start)  # Always permit an agent to leave its current cell.
    goal_set = {
        goal for goal in goals
        if _valid_cell(tiles, goal)
        and tiles[goal[1]][goal[0]] != "wall"
        and goal not in blocked
    }
    if not goal_set or tiles[start[1]][start[0]] == "wall":
        return PathResult([], inf, 0, (perf_counter() - started) * 1000, None)
    if start in goal_set:
        return PathResult([start], 0.0, 1, (perf_counter() - started) * 1000, start)

    costs = cell_costs or {}
    # Unspecified cells default to cost 1.0, so include that in the lower bound.
    positive_costs = [1.0] + [float(value) for value in costs.values() if value > 0]
    min_step_cost = min(positive_costs)

    def heuristic(cell: Cell) -> float:
        x, y = cell
        return min(abs(x - gx) + abs(y - gy) for gx, gy in goal_set) * min_step_cost

    serial = count()
    open_heap: list[tuple[float, float, int, Cell]] = []
    start_h = heuristic(start)
    heappush(open_heap, (start_h, start_h, next(serial), start))

    came_from: dict[Cell, Cell] = {}
    g_score: dict[Cell, float] = {start: 0.0}
    closed: set[Cell] = set()
    expanded = 0
    width = len(tiles[0]) if tiles else 0
    height = len(tiles)

    while open_heap:
        _, _, _, current = heappop(open_heap)
        if current in closed:
            continue
        expanded += 1
        if current in goal_set:
            elapsed = (perf_counter() - started) * 1000
            return PathResult(
                _reconstruct_path(came_from, current),
                g_score[current], expanded, elapsed, current,
            )
        closed.add(current)

        x, y = current
        for neighbor in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)):
            nx, ny = neighbor
            if not (0 <= nx < width and 0 <= ny < height):
                continue
            if neighbor in closed or neighbor in blocked:
                continue
            if tiles[ny][nx] == "wall":
                continue
            step_cost = float(costs.get(neighbor, 1.0))
            if step_cost <= 0:
                raise ValueError(f"Cell costs must be positive; got {step_cost} at {neighbor}")
            tentative_g = g_score[current] + step_cost
            if tentative_g < g_score.get(neighbor, inf):
                came_from[neighbor] = current
                g_score[neighbor] = tentative_g
                h = heuristic(neighbor)
                heappush(open_heap, (tentative_g + h, h, next(serial), neighbor))

    elapsed = (perf_counter() - started) * 1000
    return PathResult([], inf, expanded, elapsed, None)


def astar_search(
    tiles: Sequence[Sequence[str]],
    start: Cell,
    goal: Cell,
    *,
    blocked_cells: Iterable[Cell] | None = None,
    cell_costs: Mapping[Cell, float] | None = None,
) -> PathResult:
    """Find a minimum-cost path to one goal cell."""
    return astar_to_any_goal(
        tiles, start, [goal], blocked_cells=blocked_cells, cell_costs=cell_costs
    )
