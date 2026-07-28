import os
import tempfile
import unittest
from unittest.mock import patch

import numpy as np

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PyQt6.QtCore import QRectF, QSize
from PyQt6.QtGui import QColor, QPixmap
from PyQt6.QtWidgets import QApplication

from widgets.gps_track import GPSTrack
from widgets.logo_overlay import LogoOverlay


class OverlayPaintCacheTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls._app = QApplication.instance() or QApplication([])

    def test_gps_mapping_uses_precomputed_window_bounds(self):
        widget = GPSTrack()
        widget._time_data = np.arange(101, dtype=np.float64)
        widget._x_data = np.arange(101, dtype=np.float64)
        widget._y_data = np.arange(101, dtype=np.float64) * 0.5
        widget.set_time_window_bounds(10.0, 10.0)
        widget.set_current_time(50.0)

        self.assertEqual(widget._visible_indices[0], 40)
        self.assertEqual(widget._visible_indices[-1], 60)
        self.assertEqual(widget._map_bounds, (40.0, 15.0, 20.0))

        plot_rect = QRectF(0, 0, 100, 100)
        point = widget._mapped_point(50, plot_rect)
        self.assertAlmostEqual(point.x(), 50.0)
        self.assertAlmostEqual(point.y(), 50.0)

        with (
            patch("widgets.gps_track.np.min", side_effect=AssertionError),
            patch("widgets.gps_track.np.max", side_effect=AssertionError),
        ):
            self.assertEqual(len(widget._mapped_visible_points(plot_rect)), 21)
            self.assertIsNotNone(widget._heading_angle(plot_rect))

    def test_logo_scaled_pixmap_cache_invalidates_on_size_and_path_changes(self):
        widget = LogoOverlay()

        with tempfile.TemporaryDirectory() as tmpdir:
            first_path = os.path.join(tmpdir, "logo-a.png")
            second_path = os.path.join(tmpdir, "logo-b.png")

            first_logo = QPixmap(80, 40)
            first_logo.fill(QColor("red"))
            self.assertTrue(first_logo.save(first_path))

            second_logo = QPixmap(40, 80)
            second_logo.fill(QColor("blue"))
            self.assertTrue(second_logo.save(second_path))

            widget.set_logo_path(first_path)
            first_scaled = widget._scaled_logo_pixmap(QSize(60, 60))
            cached_scaled = widget._scaled_logo_pixmap(QSize(60, 60))
            self.assertFalse(first_scaled.isNull())
            self.assertEqual(first_scaled.cacheKey(), cached_scaled.cacheKey())

            widget.set_logo_size(70, 50)
            self.assertTrue(widget._scaled_pixmap.isNull())
            resized_scaled = widget._scaled_logo_pixmap(QSize(70, 50))
            self.assertFalse(resized_scaled.isNull())

            widget.set_logo_path(second_path)
            self.assertTrue(widget._scaled_pixmap.isNull())
            second_scaled = widget._scaled_logo_pixmap(QSize(70, 50))
            self.assertFalse(second_scaled.isNull())
            self.assertNotEqual(resized_scaled.cacheKey(), second_scaled.cacheKey())


if __name__ == "__main__":
    unittest.main()
