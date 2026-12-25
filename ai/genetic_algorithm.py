"""Permutation Genetic Algorithm and exact brute-force route benchmark.

All operators are implemented directly (no optimization framework).
The chromosome is a permutation of treasure-node indices.
"""
from __future__ import annotations

from dataclasses import dataclass
from itertools import permutations
from math import inf, isfinite
from random import Random
from time import perf_counter
from typing import Callable, Iterable, Mapping, Sequence


@dataclass(frozen=True)
class GAConfig:
    population_size: int = 60
    generations: int = 120
    crossover_rate: float = 0.90
    mutation_rate: float = 0.18
    elite_count: int = 3
    tournament_size: int = 4

    def validate(self) -> None:
        if self.population_size < 4:
            raise ValueError("population_size must be >= 4")
        if self.generations < 1:
            raise ValueError("generations must be >= 1")
        if not 0 <= self.crossover_rate <= 1:
            raise ValueError("crossover_rate must be between 0 and 1")
        if not 0 <= self.mutation_rate <= 1:
            raise ValueError("mutation_rate must be between 0 and 1")
        if not 1 <= self.elite_count < self.population_size:
            raise ValueError("elite_count must be in [1, population_size)")
        if self.tournament_size < 2:
            raise ValueError("tournament_size must be >= 2")


@dataclass(frozen=True)
class GAResult:
    route: tuple[int, ...]
    best_cost: float
    best_history: tuple[float, ...]
    mean_history: tuple[float, ...]
    evaluations: int
    elapsed_ms: float
    seed: int


def route_cost(
    route: Sequence[int],
    distance_matrix: Sequence[Sequence[float]],
    *,
    exit_index: int,
    recovery_index: int | None = None,
    include_recovery: bool = False,
) -> float:
    """Cost from node 0, optionally via recovery, through route, then exit."""
    if not route:
        return 0.0 if exit_index == 0 else float(distance_matrix[0][exit_index])
    total = 0.0
    current = 0
    if include_recovery:
        if recovery_index is None:
            return inf
        leg = float(distance_matrix[current][recovery_index])
        if not isfinite(leg):
            return inf
        total += leg
        current = recovery_index
    for node in route:
        leg = float(distance_matrix[current][node])
        if not isfinite(leg):
            return inf
        total += leg
        current = node
    final_leg = float(distance_matrix[current][exit_index])
    if not isfinite(final_leg):
        return inf
    return total + final_leg


def _order_crossover(parent_a: Sequence[int], parent_b: Sequence[int], rng: Random) -> list[int]:
    """Order crossover (OX), preserving a valid permutation."""
    n = len(parent_a)
    if n < 2:
        return list(parent_a)
    left, right = sorted(rng.sample(range(n), 2))
    child: list[int | None] = [None] * n
    child[left:right + 1] = parent_a[left:right + 1]
    used = set(child[left:right + 1])
    fill_values = [gene for gene in parent_b[right + 1:] + parent_b[:right + 1] if gene not in used]
    fill_positions = list(range(right + 1, n)) + list(range(0, left))
    for pos, gene in zip(fill_positions, fill_values):
        child[pos] = gene
    return [int(gene) for gene in child]


def _mutate(route: list[int], rng: Random) -> None:
    """Swap or inversion mutation."""
    if len(route) < 2:
        return
    i, j = sorted(rng.sample(range(len(route)), 2))
    if rng.random() < 0.5:
        route[i], route[j] = route[j], route[i]
    else:
        route[i:j + 1] = reversed(route[i:j + 1])


def _tournament(population: Sequence[tuple[int, ...]], fitnesses: Sequence[float], rng: Random, size: int) -> tuple[int, ...]:
    candidates = [rng.randrange(len(population)) for _ in range(size)]
    winner = min(candidates, key=lambda idx: fitnesses[idx])
    return population[winner]


def genetic_optimize_route(
    target_nodes: Sequence[int],
    distance_matrix: Sequence[Sequence[float]],
    *,
    exit_index: int,
    recovery_index: int | None = None,
    include_recovery: bool = False,
    config: GAConfig | None = None,
    seed: int = 42,
) -> GAResult:
    config = config or GAConfig()
    config.validate()
    genes = tuple(int(g) for g in target_nodes)
    if len(set(genes)) != len(genes):
        raise ValueError("target_nodes must not contain duplicates")
    if not genes:
        cost = route_cost((), distance_matrix, exit_index=exit_index)
        return GAResult((), cost, (cost,), (cost,), 1, 0.0, seed)
    if len(genes) == 1:
        started = perf_counter()
        cost = route_cost(genes, distance_matrix, exit_index=exit_index,
                          recovery_index=recovery_index, include_recovery=include_recovery)
        elapsed = (perf_counter() - started) * 1000
        return GAResult(genes, cost, (cost,), (cost,), 1, elapsed, seed)

    rng = Random(seed)
    started = perf_counter()
    population: list[tuple[int, ...]] = []
    # Include one nearest-neighbor seed chromosome as a useful starting point.
    remaining = list(genes)
    nearest_route: list[int] = []
    current = recovery_index if include_recovery and recovery_index is not None else 0
    while remaining:
        next_node = min(remaining, key=lambda node: distance_matrix[current][node])
        nearest_route.append(next_node)
        remaining.remove(next_node)
        current = next_node
    population.append(tuple(nearest_route))
    while len(population) < config.population_size:
        candidate = list(genes)
        rng.shuffle(candidate)
        population.append(tuple(candidate))

    evaluations = 0
    best_route: tuple[int, ...] = tuple(population[0])
    best_cost = inf
    best_history: list[float] = []
    mean_history: list[float] = []

    for _generation in range(config.generations):
        fitnesses = [route_cost(
            chromosome, distance_matrix,
            exit_index=exit_index,
            recovery_index=recovery_index,
            include_recovery=include_recovery,
        ) for chromosome in population]
        evaluations += len(population)
        generation_best_idx = min(range(len(population)), key=lambda idx: fitnesses[idx])
        generation_best = fitnesses[generation_best_idx]
        if generation_best < best_cost:
            best_cost = generation_best
            best_route = tuple(population[generation_best_idx])
        finite_fitness = [value for value in fitnesses if isfinite(value)]
        generation_mean = sum(finite_fitness) / len(finite_fitness) if finite_fitness else inf
        best_history.append(best_cost)
        mean_history.append(generation_mean)

        ranked = sorted(range(len(population)), key=lambda idx: fitnesses[idx])
        next_population = [population[idx] for idx in ranked[:config.elite_count]]
        while len(next_population) < config.population_size:
            parent_a = _tournament(population, fitnesses, rng, config.tournament_size)
            parent_b = _tournament(population, fitnesses, rng, config.tournament_size)
            if rng.random() < config.crossover_rate:
                child = _order_crossover(parent_a, parent_b, rng)
            else:
                child = list(parent_a)
            if rng.random() < config.mutation_rate:
                _mutate(child, rng)
            next_population.append(tuple(child))
        population = next_population

    # Evaluate final population so the reported result includes the final generation.
    final_fitnesses = [route_cost(
        chromosome, distance_matrix,
        exit_index=exit_index,
        recovery_index=recovery_index,
        include_recovery=include_recovery,
    ) for chromosome in population]
    evaluations += len(population)
    final_idx = min(range(len(population)), key=lambda idx: final_fitnesses[idx])
    if final_fitnesses[final_idx] < best_cost:
        best_cost = final_fitnesses[final_idx]
        best_route = tuple(population[final_idx])
    elapsed = (perf_counter() - started) * 1000
    return GAResult(best_route, best_cost, tuple(best_history), tuple(mean_history), evaluations, elapsed, seed)


def brute_force_optimize_route(
    target_nodes: Sequence[int],
    distance_matrix: Sequence[Sequence[float]],
    *,
    exit_index: int,
    recovery_index: int | None = None,
    include_recovery: bool = False,
) -> tuple[tuple[int, ...], float, int, float]:
    """Exact reference solution; intended for the assignment's 8-target case."""
    started = perf_counter()
    best_route: tuple[int, ...] = ()
    best_cost = inf
    evaluated = 0
    for route in permutations(tuple(target_nodes)):
        cost = route_cost(
            route, distance_matrix, exit_index=exit_index,
            recovery_index=recovery_index, include_recovery=include_recovery,
        )
        evaluated += 1
        if cost < best_cost:
            best_cost = cost
            best_route = tuple(route)
    elapsed = (perf_counter() - started) * 1000
    return best_route, best_cost, evaluated, elapsed
