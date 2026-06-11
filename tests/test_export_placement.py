import unittest

from controllers.export_renderer import mapped_overlay_rect


class ExportPlacementTest(unittest.TestCase):
    def test_gps_bottom_left_rect_maps_to_same_relative_export_rect(self):
        item = {
            "geometry": {"x": 20, "y": 190, "width": 150, "height": 150},
            "source_size": (640, 360),
            "widget_size": (150, 150),
        }

        x, y, width, height, scale_x, scale_y = mapped_overlay_rect(item, 1920, 1080)

        self.assertAlmostEqual(x, 60.0)
        self.assertAlmostEqual(y, 570.0)
        self.assertAlmostEqual(width, 450.0)
        self.assertAlmostEqual(height, 450.0)
        self.assertAlmostEqual(scale_x, 3.0)
        self.assertAlmostEqual(scale_y, 3.0)

    def test_input_hud_keeps_bottom_right_relative_position(self):
        item = {
            "geometry": {"x": 260, "y": 230, "width": 360, "height": 110},
            "source_size": (640, 360),
            "widget_size": (360, 110),
        }

        x, y, width, height, scale_x, scale_y = mapped_overlay_rect(item, 1280, 720)

        self.assertAlmostEqual(x, 520.0)
        self.assertAlmostEqual(y, 460.0)
        self.assertAlmostEqual(width, 720.0)
        self.assertAlmostEqual(height, 220.0)
        self.assertAlmostEqual(scale_x, 2.0)
        self.assertAlmostEqual(scale_y, 2.0)

    def test_scaled_overlay_preserves_visual_size_proportionally(self):
        item = {
            "geometry": {"x": 40, "y": 30, "width": 300, "height": 300},
            "source_size": (800, 450),
            "widget_size": (150, 150),
        }

        x, y, width, height, scale_x, scale_y = mapped_overlay_rect(item, 1600, 900)

        self.assertAlmostEqual(x, 80.0)
        self.assertAlmostEqual(y, 60.0)
        self.assertAlmostEqual(width, 600.0)
        self.assertAlmostEqual(height, 600.0)
        self.assertAlmostEqual(scale_x, 4.0)
        self.assertAlmostEqual(scale_y, 4.0)

    def test_non_uniform_geometry_renders_exact_export_size(self):
        item = {
            "geometry": {"x": 100, "y": 50, "width": 200, "height": 100},
            "source_size": (1000, 500),
            "widget_size": (100, 100),
        }

        x, y, width, height, scale_x, scale_y = mapped_overlay_rect(item, 2000, 1000)

        self.assertAlmostEqual(x, 200.0)
        self.assertAlmostEqual(y, 100.0)
        self.assertAlmostEqual(width, 400.0)
        self.assertAlmostEqual(height, 200.0)
        self.assertAlmostEqual(scale_x, 4.0)
        self.assertAlmostEqual(scale_y, 2.0)


if __name__ == "__main__":
    unittest.main()
