import unittest

from systems.quest_system import (
    OPTIONAL_CHEST_IDS,
    RUNE_ORDER,
    SEAL_CHEST_IDS,
    QuestProgress,
)


class ShatteredSealQuestTests(unittest.TestCase):
    def test_optional_caches_do_not_count_as_ancient_seals(self):
        quest = QuestProgress()
        for chest_id in OPTIONAL_CHEST_IDS:
            self.assertEqual(quest.collect_chest(chest_id), "cache")
        self.assertEqual(quest.cache_count, 5)
        self.assertEqual(quest.seal_count, 0)
        self.assertFalse(quest.boss_unlocked)
        self.assertFalse(quest.can_exit)

    def test_three_seals_unlock_rune_trial_but_not_boss(self):
        quest = QuestProgress()
        for chest_id in SEAL_CHEST_IDS:
            self.assertEqual(quest.collect_chest(chest_id), "seal")
        self.assertEqual(quest.seal_count, 3)
        self.assertEqual(quest.activate_rune("ember"), "advanced")
        self.assertFalse(quest.boss_unlocked)
        self.assertFalse(quest.boss_defeated)

    def test_runes_must_be_activated_in_order(self):
        quest = QuestProgress()
        for chest_id in SEAL_CHEST_IDS:
            quest.collect_chest(chest_id)
        self.assertEqual(quest.activate_rune("tide"), "wrong_order")
        self.assertEqual(quest.rune_progress, 0)
        self.assertEqual(quest.next_rune, RUNE_ORDER[0])
        self.assertEqual(quest.activate_rune("ember"), "advanced")
        self.assertEqual(quest.activate_rune("tide"), "advanced")
        self.assertEqual(quest.activate_rune("verdant"), "solved")
        self.assertTrue(quest.puzzle_solved)
        self.assertTrue(quest.boss_spawned)
        self.assertTrue(quest.boss_unlocked)

    def test_boss_must_be_defeated_before_exit_opens(self):
        quest = QuestProgress()
        for chest_id in SEAL_CHEST_IDS:
            quest.collect_chest(chest_id)
        for rune_id in RUNE_ORDER:
            quest.activate_rune(rune_id)
        self.assertFalse(quest.can_exit)
        self.assertEqual(quest.gate_status(), "Defeat the Vault Guardian first.")
        self.assertTrue(quest.defeat_boss())
        self.assertTrue(quest.can_exit)
        self.assertEqual(quest.gate_status(), "The exit is open.")

    def test_boss_cannot_be_defeated_before_puzzle_is_solved(self):
        quest = QuestProgress()
        for chest_id in SEAL_CHEST_IDS:
            quest.collect_chest(chest_id)
        self.assertFalse(quest.defeat_boss())
        self.assertFalse(quest.boss_defeated)

    def test_chests_can_only_be_collected_once(self):
        quest = QuestProgress()
        self.assertEqual(quest.collect_chest("relic_1"), "seal")
        self.assertIsNone(quest.collect_chest("relic_1"))
        self.assertEqual(quest.seal_count, 1)
        self.assertEqual(quest.total_chests, 1)

    def test_unknown_chest_is_ignored(self):
        quest = QuestProgress()
        self.assertIsNone(quest.collect_chest("not_a_real_chest"))
        self.assertEqual(quest.total_chests, 0)


if __name__ == "__main__":
    unittest.main()
