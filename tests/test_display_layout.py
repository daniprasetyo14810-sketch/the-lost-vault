import unittest

from game.display_layout import choose_display_mode, fit_viewport, fit_windowed_size


class DisplayLayoutTests(unittest.TestCase):
    def test_fits_standard_16_9_without_cropping(self):
        viewport = fit_viewport((1400, 840), (1366, 768))
        self.assertLessEqual(viewport.x, 1366 - viewport.width)
        self.assertLessEqual(viewport.y, 768 - viewport.height)
        self.assertEqual((viewport.width, viewport.height), (1280, 768))

    def test_preserves_aspect_ratio_for_wide_window(self):
        viewport = fit_viewport((1400, 840), (1920, 900))
        self.assertEqual((viewport.width, viewport.height), (1500, 900))
        self.assertEqual(viewport.x, 210)
        self.assertEqual(viewport.y, 0)

    def test_fullscreen_selected_when_desktop_is_too_small(self):
        mode, size = choose_display_mode((1400, 840), (1366, 768))
        self.assertEqual(mode, "fullscreen")
        self.assertEqual(size, (1366, 768))

    def test_native_window_selected_when_desktop_has_room(self):
        mode, size = choose_display_mode((1400, 840), (1920, 1080))
        self.assertEqual(mode, "windowed")
        self.assertEqual(size, (1400, 840))

    def test_windowed_size_fits_small_desktop_with_margin(self):
        width, height = fit_windowed_size((1400, 840), (1366, 768))
        self.assertLessEqual(width, 1366 - 40)
        self.assertLessEqual(height, 768 - 72)
        self.assertAlmostEqual(width / height, 1400 / 840, places=2)

    def test_rejects_invalid_dimensions(self):
        with self.assertRaises(ValueError):
            fit_viewport((0, 840), (1366, 768))


if __name__ == "__main__":
    unittest.main()
