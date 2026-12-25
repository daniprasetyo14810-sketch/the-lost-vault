import unittest

from ai.agent import IntelligentAgent
from experiments.common import create_static_tour_problem
from ai.genetic_algorithm import GAConfig


class FuzzyAgentBehaviorTests(unittest.TestCase):
    def test_fuzzy_changes_first_agent_waypoint(self):
        problem = create_static_tour_problem()
        agent = IntelligentAgent(GAConfig(30, 55, .9, .16, 2, 3))

        safe = agent.assess(100, 100, 0)
        safe_plan = agent.optimize_tour(problem, seed=123, include_recovery=safe.recovery_priority >= 66)
        safe_first_action = "HEALING ROOM" if safe.recovery_priority >= 66 else problem.node_names[safe_plan.route[0]]

        vulnerable = agent.assess(100, 20, 15)
        vulnerable_plan = agent.optimize_tour(problem, seed=123, include_recovery=vulnerable.recovery_priority >= 66)
        vulnerable_first_action = "HEALING ROOM" if vulnerable.recovery_priority >= 66 else problem.node_names[vulnerable_plan.route[0]]

        self.assertNotEqual(safe_first_action, vulnerable_first_action)
        self.assertNotEqual(safe.recovery_priority, vulnerable.recovery_priority)
        self.assertEqual(vulnerable_first_action, "HEALING ROOM")


if __name__ == "__main__":
    unittest.main()
