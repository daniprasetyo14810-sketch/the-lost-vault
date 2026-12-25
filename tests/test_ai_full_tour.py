import math
import unittest

from ai.agent import IntelligentAgent
from experiments.common import create_static_tour_problem
from ai.genetic_algorithm import GAConfig, route_cost


class FullAIGATourTests(unittest.TestCase):
    def test_ga_tour_covers_all_eight_targets_and_exit(self):
        problem = create_static_tour_problem()
        agent = IntelligentAgent(GAConfig(32, 65, .9, .16, 2, 4))
        result = agent.optimize_tour(problem, seed=2026, include_recovery=False)
        self.assertEqual(len(result.route), 8)
        self.assertEqual(set(result.route), set(problem.target_node_indices))
        self.assertTrue(math.isfinite(result.best_cost))
        check_cost = route_cost(result.route, problem.distance_matrix, exit_index=problem.exit_index)
        self.assertAlmostEqual(result.best_cost, check_cost)

    def test_recovery_tour_covers_all_treasures_and_includes_heal_leg(self):
        problem = create_static_tour_problem()
        agent = IntelligentAgent(GAConfig(32, 65, .9, .16, 2, 4))
        result = agent.optimize_tour(problem, seed=2026, include_recovery=True)
        self.assertEqual(set(result.route), set(problem.target_node_indices))
        self.assertTrue(math.isfinite(result.best_cost))
        check_cost = route_cost(
            result.route, problem.distance_matrix,
            exit_index=problem.exit_index,
            recovery_index=problem.healing_index,
            include_recovery=True,
        )
        self.assertAlmostEqual(result.best_cost, check_cost)


if __name__ == "__main__":
    unittest.main()
