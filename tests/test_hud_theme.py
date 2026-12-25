import unittest

from game.hud_theme import (
    HUD_PALETTE,
    MINIMAP_CELL_SIZE,
    keycap_width,
    minimap_geometry,
    minimap_legend_fits,
)


class HudThemeTests(unittest.TestCase):
    def test_keycaps_fit_the_controls_columns(self):
        self.assertEqual(keycap_width("E"), 22)
        self.assertEqual(keycap_width("WASD"), 34)
        self.assertEqual(keycap_width("SHIFT"), 40)
        self.assertLessEqual(keycap_width("VERY_LONG_KEY"), 43)

    def test_minimap_is_centered_in_its_card(self):
        origin, size = minimap_geometry(1182, 692, 172, 25, 20)
        self.assertEqual(size, (75, 60))
        self.assertEqual(origin, (1230, 721))

    def test_minimap_legend_fits_compact_card(self):
        self.assertTrue(minimap_legend_fits(172, 3))
        self.assertFalse(minimap_legend_fits(120, 3))

    def test_hud_palette_has_dark_fantasy_metal_tones(self):
        self.assertEqual(HUD_PALETTE["frame_bronze"], (135, 99, 58))
        self.assertEqual(HUD_PALETTE["gold_highlight"], (225, 180, 91))
        self.assertEqual(MINIMAP_CELL_SIZE, 3)


if __name__ == "__main__":
    unittest.main()
