"""GA parameter study and exact brute-force comparison for eight treasures.

Run from project root:
    py experiments/ga_experiment.py
"""
from __future__ import annotations

import csv
import statistics
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from ai.genetic_algorithm import GAConfig, brute_force_optimize_route, genetic_optimize_route
from experiments.common import create_static_tour_problem

CONFIGS = {
    "P1_small_population": GAConfig(30, 70, 0.90, 0.10, 2, 3),
    "P2_balanced": GAConfig(50, 110, 0.90, 0.16, 3, 4),
    "P3_exploration": GAConfig(70, 150, 0.90, 0.24, 4, 5),
    "P4_large_population": GAConfig(90, 180, 0.90, 0.10, 5, 5),
}
SEEDS = (11, 22, 33, 44, 55)


def main() -> None:
    problem = create_static_tour_problem()
    exact_route, exact_cost, exact_evaluations, exact_ms = brute_force_optimize_route(
        problem.target_node_indices, problem.distance_matrix,
        exit_index=problem.exit_index,
    )
    print("=== EXACT BRUTE FORCE (8 TREASURES) ===")
    print(f"Permutations evaluated: {exact_evaluations:,}")
    print(f"Optimal route cost: {exact_cost:.3f}")
    print(f"Optimal route: {[problem.node_names[i] for i in exact_route]}")
    print(f"Execution time: {exact_ms:.3f} ms")

    result_dir = ROOT / "results" / "genetic_algorithm"
    result_dir.mkdir(parents=True, exist_ok=True)
    run_rows = []
    summary_rows = []
    convergence_rows = []

    for config_name, config in CONFIGS.items():
        results = []
        for seed in SEEDS:
            result = genetic_optimize_route(
                problem.target_node_indices, problem.distance_matrix,
                exit_index=problem.exit_index,
                config=config, seed=seed,
            )
            results.append(result)
            gap = ((result.best_cost - exact_cost) / exact_cost * 100.0) if exact_cost else 0.0
            run_rows.append({
                "configuration": config_name,
                "seed": seed,
                "population_size": config.population_size,
                "generations": config.generations,
                "crossover_rate": config.crossover_rate,
                "mutation_rate": config.mutation_rate,
                "elite_count": config.elite_count,
                "best_cost": round(result.best_cost, 4),
                "optimal_cost": round(exact_cost, 4),
                "optimality_gap_percent": round(gap, 4),
                "evaluations": result.evaluations,
                "execution_time_ms": round(result.elapsed_ms, 4),
                "route": " > ".join(problem.node_names[i] for i in result.route),
            })
            for generation, (best_value, mean_value) in enumerate(zip(result.best_history, result.mean_history), start=1):
                convergence_rows.append({
                    "configuration": config_name,
                    "seed": seed,
                    "generation": generation,
                    "best_cost": round(best_value, 5),
                    "mean_population_cost": round(mean_value, 5),
                })

        costs = [result.best_cost for result in results]
        summary_rows.append({
            "configuration": config_name,
            "population_size": config.population_size,
            "generations": config.generations,
            "crossover_rate": config.crossover_rate,
            "mutation_rate": config.mutation_rate,
            "elite_count": config.elite_count,
            "runs": len(results),
            "best_cost": round(min(costs), 4),
            "mean_best_cost": round(statistics.mean(costs), 4),
            "std_best_cost": round(statistics.stdev(costs), 4) if len(costs) > 1 else 0.0,
            "optimal_cost_brute_force": round(exact_cost, 4),
            "mean_gap_percent": round(statistics.mean(((v-exact_cost)/exact_cost*100.0) if exact_cost else 0.0 for v in costs), 4),
            "best_run_time_ms": round(min(r.elapsed_ms for r in results), 4),
            "mean_run_time_ms": round(statistics.mean(r.elapsed_ms for r in results), 4),
        })

    def write_csv(path: Path, rows: list[dict]) -> None:
        with path.open("w", newline="", encoding="utf-8") as handle:
            writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
            writer.writeheader()
            writer.writerows(rows)

    write_csv(result_dir / "ga_parameter_runs.csv", run_rows)
    write_csv(result_dir / "ga_parameter_summary.csv", summary_rows)
    write_csv(result_dir / "ga_convergence_curves.csv", convergence_rows)
    write_csv(result_dir / "brute_force_reference.csv", [{
        "target_count": 8,
        "permutations_evaluated": exact_evaluations,
        "optimal_cost": round(exact_cost, 4),
        "execution_time_ms": round(exact_ms, 4),
        "optimal_route": " > ".join(problem.node_names[i] for i in exact_route),
    }])

    try:
        import matplotlib.pyplot as plt
        fig, axis = plt.subplots(figsize=(9, 5))
        for config_name in CONFIGS:
            rows = [r for r in convergence_rows if r["configuration"] == config_name]
            max_gen = max(r["generation"] for r in rows)
            mean_best = []
            for generation in range(1, max_gen + 1):
                values = [r["best_cost"] for r in rows if r["generation"] == generation]
                mean_best.append(statistics.mean(values))
            axis.plot(range(1, max_gen + 1), mean_best, label=config_name)
        axis.axhline(exact_cost, linestyle="--", linewidth=1.5, label="Brute-force optimum")
        axis.set_title("GA Convergence – Shattered Seal Expedition (8 Targets)")
        axis.set_xlabel("Generation")
        axis.set_ylabel("Best route cost (lower is better)")
        axis.grid(alpha=0.25)
        axis.legend(fontsize=8)
        fig.tight_layout()
        plot_path = ROOT / "docs" / "ga_convergence.png"
        fig.savefig(plot_path, dpi=170, bbox_inches="tight")
        plt.close(fig)
        print(f"Convergence graph saved: {plot_path.relative_to(ROOT)}")
    except ImportError:
        print("matplotlib is not installed; CSV files created, graph skipped.")

    print("\n=== GA PARAMETER SUMMARY (4 CONFIGURATIONS × 5 SEEDS) ===")
    for row in summary_rows:
        print(
            f"{row['configuration']:22} best={row['best_cost']:.3f} "
            f"mean={row['mean_best_cost']:.3f} std={row['std_best_cost']:.3f} "
            f"gap={row['mean_gap_percent']:.2f}%"
        )
    print(f"\nGA runs: {len(run_rows)}; exact permutations: {exact_evaluations:,}")
    print(f"Results saved to: {result_dir.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
