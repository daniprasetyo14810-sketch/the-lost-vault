import unittest

from ai.genetic_algorithm import (
    GAConfig, brute_force_optimize_route, genetic_optimize_route, route_cost,
)


class GeneticAlgorithmTests(unittest.TestCase):
    def setUp(self):
        # Node 0=start, 1..4=targets, 5=exit, 6=healing.
        self.matrix = [
            [0, 4, 2, 7, 3, 8, 5],
            [4, 0, 3, 5, 6, 4, 2],
            [2, 3, 0, 4, 5, 6, 3],
            [7, 5, 4, 0, 2, 3, 5],
            [3, 6, 5, 2, 0, 4, 2],
            [8, 4, 6, 3, 4, 0, 6],
            [5, 2, 3, 5, 2, 6, 0],
        ]
        self.targets = (1, 2, 3, 4)

    def test_ga_returns_valid_permutation(self):
        result = genetic_optimize_route(
            self.targets, self.matrix, exit_index=5,
            config=GAConfig(24, 45, .9, .2, 2, 3), seed=9,
        )
        self.assertEqual(set(result.route), set(self.targets))
        self.assertEqual(len(result.route), len(self.targets))
        self.assertGreater(result.evaluations, 0)
        self.assertTrue(all(a >= b for a, b in zip(result.best_history[1:], result.best_history[:-1])))

    def test_ga_is_reproducible_for_same_seed(self):
        config = GAConfig(24, 35, .9, .15, 2, 3)
        a = genetic_optimize_route(self.targets, self.matrix, exit_index=5, config=config, seed=77)
        b = genetic_optimize_route(self.targets, self.matrix, exit_index=5, config=config, seed=77)
        self.assertEqual(a.route, b.route)
        self.assertEqual(a.best_cost, b.best_cost)

    def test_brute_force_is_never_worse_than_ga(self):
        _, exact_cost, evaluated, _ = brute_force_optimize_route(
            self.targets, self.matrix, exit_index=5
        )
        result = genetic_optimize_route(
            self.targets, self.matrix, exit_index=5,
            config=GAConfig(40, 100, .9, .18, 3, 4), seed=22,
        )
        self.assertEqual(evaluated, 24)
        self.assertLessEqual(exact_cost, result.best_cost)

    def test_recovery_node_is_included_in_route_cost(self):
        regular = route_cost((1, 2, 3, 4), self.matrix, exit_index=5)
        recovery = route_cost((1, 2, 3, 4), self.matrix, exit_index=5,
                              recovery_index=6, include_recovery=True)
        self.assertNotEqual(regular, recovery)


if __name__ == "__main__":
    unittest.main()
