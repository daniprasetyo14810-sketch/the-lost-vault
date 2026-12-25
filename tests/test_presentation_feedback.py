import unittest

from game.boss_animation import (
    BOSS_DEATH_DURATION,
    BOSS_RECOVERY_DURATION,
    BOSS_WINDUP_DURATION,
    boss_animation_action,
    boss_frame_index,
)
from game.effects import QuestBurst, burst_alpha, burst_ring_radius
from game.minimap import cell_origin, marker_color, tile_color


class BossAnimationTests(unittest.TestCase):
    def test_boss_states_map_to_directional_sprite_actions(self):
        self.assertEqual(boss_animation_action("DORMANT"), "idle")
        self.assertEqual(boss_animation_action("CHASE"), "walk")
        self.assertEqual(boss_animation_action("WINDUP"), "attack")
        self.assertEqual(boss_animation_action("HURT"), "hurt")
        self.assertEqual(boss_animation_action("RECOVER"), "idle")
        self.assertEqual(boss_animation_action("DEATH", dead=True), "death")

    def test_boss_attack_animation_advances_once_during_windup(self):
        self.assertEqual(boss_frame_index("attack", 0, 6, windup_remaining=BOSS_WINDUP_DURATION), 0)
        self.assertGreater(boss_frame_index("attack", 0, 6, windup_remaining=0.36), 0)
        self.assertEqual(boss_frame_index("attack", 0, 6, windup_remaining=0), 5)

    def test_boss_frame_index_is_clamped_and_looping_actions_cycle(self):
        self.assertEqual(boss_frame_index("walk", -1, 6), 0)
        self.assertEqual(boss_frame_index("hurt", 100, 2), 1)
        self.assertEqual(boss_frame_index("idle", 2.0, 4), 0)
        self.assertEqual(boss_frame_index("walk", 1.0, 6), 1)
        self.assertEqual(boss_frame_index("idle", 1, 0), 0)

    def test_boss_timing_constants_are_positive(self):
        self.assertGreater(BOSS_WINDUP_DURATION, 0)
        self.assertGreater(BOSS_RECOVERY_DURATION, 0)
        self.assertGreater(BOSS_DEATH_DURATION, BOSS_RECOVERY_DURATION)


class QuestBurstTests(unittest.TestCase):
    def test_burst_progress_and_lifetime(self):
        burst = QuestBurst((100, 120), (230, 170, 80), "SEAL RECOVERED")
        self.assertEqual(burst.progress, 0.0)
        self.assertTrue(burst.alive)
        burst.update(0.675)
        self.assertAlmostEqual(burst.progress, 0.5)
        burst.update(2.0)
        self.assertFalse(burst.alive)
        self.assertEqual(burst.progress, 1.0)

    def test_burst_visual_values_are_bounded(self):
        self.assertEqual(burst_ring_radius(-1), 12)
        self.assertEqual(burst_ring_radius(1), 86)
        self.assertEqual(burst_alpha(0), 255)
        self.assertEqual(burst_alpha(1), 0)


class MinimapTests(unittest.TestCase):
    def test_minimap_cell_origin(self):
        self.assertEqual(cell_origin((20, 30), 4, 3, 5), (32, 50))

    def test_zone_and_wall_colors(self):
        self.assertEqual(tile_color("wall", "ancient"), (36, 39, 51))
        self.assertEqual(tile_color("floor", "crystal"), (60, 112, 147))
        self.assertEqual(tile_color("floor", "sanctuary"), (83, 112, 68))

    def test_objective_marker_colors_are_distinct(self):
        colors = {marker_color(kind) for kind in ("player", "seal", "cache", "rune", "healing", "boss", "exit")}
        self.assertEqual(len(colors), 7)


if __name__ == "__main__":
    unittest.main()
