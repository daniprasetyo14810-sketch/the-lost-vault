import unittest

from experiments.full_expedition_validation import simulate_planning_run


class FinalExpeditionValidationTests(unittest.TestCase):
    def test_normal_resources_complete_all_quest_stages(self):
        result = simulate_planning_run(
            seed=11, scenario="NORMAL_RESOURCES", health=100, energy=100, danger=5
        )
        self.assertEqual(result["planning_validation"], "PASS")
        self.assertEqual(result["chests_collected"], 8)
        self.assertEqual(result["seals_collected"], 3)
        self.assertEqual(result["caches_collected"], 5)
        self.assertEqual(result["runes_solved"], 3)
        self.assertTrue(result["boss_unlock"])
        self.assertTrue(result["boss_defeated_state"])
        self.assertTrue(result["exit_unlocked"])
        self.assertFalse(result["recovery_included"])

    def test_critical_resources_insert_sanctuary_before_treasure_route(self):
        result = simulate_planning_run(
            seed=22, scenario="CRITICAL_RESOURCES", health=20, energy=20, danger=15
        )
        self.assertEqual(result["planning_validation"], "PASS")
        self.assertTrue(result["recovery_included"])
        self.assertEqual(result["chests_collected"], 8)
        self.assertTrue(result["exit_unlocked"])
        self.assertGreaterEqual(result["path_legs"], 14)


if __name__ == "__main__":
    unittest.main()
