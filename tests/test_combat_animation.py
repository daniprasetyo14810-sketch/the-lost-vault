import unittest

from game.combat_animation import (
    ATTACK_DURATION, ATTACK_FRAME_DURATIONS, ATTACK_IMPACT_TIME, attack_phase,
    animation_frame_index, should_apply_attack_hit, slash_progress,
)


class CombatAnimationTests(unittest.TestCase):
    def test_six_frames_play_in_order_with_non_uniform_timing(self):
        self.assertEqual(len(ATTACK_FRAME_DURATIONS), 6)
        self.assertAlmostEqual(sum(ATTACK_FRAME_DURATIONS), ATTACK_DURATION)
        sample_times = [0.02, 0.14, 0.24, ATTACK_IMPACT_TIME + 0.005, 0.39, 0.50]
        indices = [animation_frame_index(t, 6) for t in sample_times]
        self.assertEqual(indices, [0, 1, 2, 3, 4, 5])

    def test_frame_index_is_clamped(self):
        self.assertEqual(animation_frame_index(-1.0, 6), 0)
        self.assertEqual(animation_frame_index(99.0, 6), 5)

    def test_hit_occurs_once_at_the_impact_frame(self):
        self.assertFalse(should_apply_attack_hit(ATTACK_IMPACT_TIME - 0.001, False))
        self.assertTrue(should_apply_attack_hit(ATTACK_IMPACT_TIME, False))
        self.assertFalse(should_apply_attack_hit(ATTACK_DURATION, True))

    def test_phase_names_match_animation_frames(self):
        self.assertEqual(attack_phase(0.02), "ANTICIPATION")
        self.assertEqual(attack_phase(0.14), "PREPARE")
        self.assertEqual(attack_phase(0.24), "SWING")
        self.assertEqual(attack_phase(ATTACK_IMPACT_TIME + 0.002), "IMPACT")
        self.assertEqual(attack_phase(0.39), "FOLLOW_THROUGH")
        self.assertEqual(attack_phase(0.50), "RECOVERY")

    def test_sword_trail_is_hidden_before_swing_then_progresses(self):
        self.assertEqual(slash_progress(0.05), 0.0)
        self.assertGreater(slash_progress(0.26), 0.0)
        self.assertEqual(slash_progress(ATTACK_DURATION), 1.0)


if __name__ == "__main__":
    unittest.main()
