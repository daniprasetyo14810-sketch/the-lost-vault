import unittest

from ai.fuzzy_logic import FuzzyController, RULES, input_memberships


class FuzzyControllerTests(unittest.TestCase):
    def setUp(self):
        self.controller = FuzzyController()

    def test_complete_27_rule_base(self):
        self.assertEqual(len(RULES), 27)
        self.assertEqual(len(set((r[0], r[1], r[2]) for r in RULES)), 27)

    def test_values_are_bounded(self):
        for values in ((0, 0, 0), (100, 100, 100), (50, 50, 50), (20, 80, 100)):
            result = self.controller.evaluate(*values)
            self.assertGreaterEqual(result.recovery_priority, 0)
            self.assertLessEqual(result.recovery_priority, 100)
            self.assertGreater(result.fired_rules, 0)

    def test_low_resources_raise_priority(self):
        safe = self.controller.evaluate(100, 100, 0)
        low_energy = self.controller.evaluate(100, 15, 0)
        low_health = self.controller.evaluate(15, 100, 0)
        self.assertGreater(low_energy.recovery_priority, safe.recovery_priority)
        self.assertGreater(low_health.recovery_priority, safe.recovery_priority)

    def test_high_danger_increases_priority(self):
        safe = self.controller.evaluate(100, 100, 0)
        danger = self.controller.evaluate(100, 100, 100)
        self.assertGreater(danger.recovery_priority, safe.recovery_priority)

    def test_memberships_sum_is_not_required_but_are_valid(self):
        for variable in ("health", "energy", "danger"):
            values = input_memberships(50, variable)
            self.assertEqual(set(values), {"low", "medium", "high"})
            for value in values.values():
                self.assertGreaterEqual(value, 0)
                self.assertLessEqual(value, 1)


if __name__ == "__main__":
    unittest.main()
