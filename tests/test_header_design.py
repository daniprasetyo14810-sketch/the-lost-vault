import unittest

from game.header_design import (
    HEADER_BRAND_POS, HEADER_FRAME, HEADER_LOCATION_POS, HEADER_OBJECTIVE_LABEL_POS,
    HEADER_OBJECTIVE_MAX_WIDTH, HEADER_OBJECTIVE_VALUE_POS, HEADER_SEAL_PANEL,
    HEADER_SURFACE_HEIGHT, HEADER_TITLE_POS, fit_text, objective_text,
)


class HeaderDesignTests(unittest.TestCase):
    def test_header_frame_fits_above_dungeon_view(self):
        x, y, width, height = HEADER_FRAME
        self.assertGreaterEqual(x, 0)
        self.assertGreaterEqual(y, 0)
        self.assertLessEqual(y + height, HEADER_SURFACE_HEIGHT)
        self.assertLessEqual(x + width, 1400)
        sx, sy, sw, sh = HEADER_SEAL_PANEL
        self.assertLessEqual(sx + sw, 1400)
        self.assertLessEqual(sy + sh, HEADER_SURFACE_HEIGHT)

    def test_header_content_starts_in_expected_order(self):
        self.assertLess(HEADER_TITLE_POS[1], HEADER_BRAND_POS[1])
        self.assertLess(HEADER_BRAND_POS[1], HEADER_LOCATION_POS[1])
        self.assertLess(HEADER_LOCATION_POS[1], HEADER_OBJECTIVE_VALUE_POS[1])
        self.assertLess(HEADER_OBJECTIVE_LABEL_POS[0], HEADER_OBJECTIVE_VALUE_POS[0])
        self.assertLess(HEADER_OBJECTIVE_VALUE_POS[0] + HEADER_OBJECTIVE_MAX_WIDTH, HEADER_SEAL_PANEL[0])

    def test_objective_pluralization_and_progression(self):
        self.assertEqual(objective_text(0, 0, False, False), "RECOVER 3 ANCIENT SEALS")
        self.assertEqual(objective_text(2, 0, False, False), "RECOVER 1 ANCIENT SEAL")
        self.assertEqual(objective_text(3, 0, False, False), "ACTIVATE THE EMBER RUNE")
        self.assertEqual(objective_text(3, 2, False, False), "ACTIVATE THE VERDANT RUNE")
        self.assertEqual(objective_text(3, 3, True, False), "DEFEAT THE VAULT GUARDIAN")
        self.assertEqual(objective_text(3, 3, True, True), "REACH THE FINAL EXIT GATE")

    def test_fit_text_respects_pixel_width(self):
        measure = lambda text: len(text) * 8
        fitted = fit_text("A VERY LONG OBJECTIVE LABEL", measure, 100)
        self.assertLessEqual(measure(fitted), 100)
        self.assertTrue(fitted.endswith("…"))

    def test_fit_text_leaves_short_text_unchanged(self):
        fitted = fit_text("RECOVER EMBER", lambda text: len(text) * 5, 100)
        self.assertEqual(fitted, "RECOVER EMBER")


if __name__ == "__main__":
    unittest.main()
