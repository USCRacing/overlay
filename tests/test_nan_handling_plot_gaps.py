import os
import unittest

import numpy as np

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PyQt6.QtWidgets import QApplication

from widgets.bar_overlay import BarOverlay
from widgets.channel_plot import ChannelPlot
from widgets.text_overlay import TextOverlay


class NanHandlingPlotGapsTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls._app = QApplication.instance() or QApplication([])

    def test_bar_overlay_formats_invalid_values_as_placeholder(self):
        widget = BarOverlay()

        widget.set_value(np.nan)
        self.assertEqual(widget._format_value(), "--")
        self.assertEqual(widget._normalized_value(), 0.0)

        widget.set_value(np.inf)
        self.assertEqual(widget._format_value(), "--")
        self.assertEqual(widget._normalized_value(), 0.0)

    def test_bar_overlay_normalizes_invalid_and_inverted_ranges(self):
        widget = BarOverlay()

        widget.set_range(100.0, 0.0)
        self.assertEqual(widget._min_value, 0.0)
        self.assertEqual(widget._max_value, 100.0)

        widget.set_range(5.0, 5.0)
        self.assertEqual(widget._min_value, 5.0)
        self.assertEqual(widget._max_value, 6.0)

        widget.set_range(np.nan, np.inf)
        self.assertEqual(widget._min_value, 0.0)
        self.assertEqual(widget._max_value, 1.0)

    def test_text_overlay_formats_invalid_values_as_placeholder(self):
        widget = TextOverlay()
        widget.set_format("{value:.1f}")

        widget.set_value(np.nan, 0.0)
        self.assertEqual(widget._formatted_text(), "--")

        widget.set_value(np.inf, 1.0)
        self.assertEqual(widget._formatted_text(), "--")

        widget.set_value(12.34, 2.0)
        self.assertEqual(widget._formatted_text(), "12.3")

    def test_channel_plot_preserves_nan_y_values_and_drops_invalid_times(self):
        plot = ChannelPlot()
        plot.set_channel_name("Oil Pressure")

        plot.set_data(
            np.array([1.0, np.nan, 3.0, 4.0]),
            np.array([0.0, 1.0, np.nan, 3.0]),
        )

        curve_x, curve_y = plot.data_curve.getData()
        np.testing.assert_allclose(curve_x, np.array([0.0, 1.0, 3.0]))
        self.assertEqual(curve_y.shape, (3,))
        self.assertEqual(curve_y[0], 1.0)
        self.assertTrue(np.isnan(curve_y[1]))
        self.assertEqual(curve_y[2], 4.0)

    def test_channel_plot_rejects_mismatched_lengths_with_warning(self):
        plot = ChannelPlot()
        plot.set_channel_name("Oil Pressure")
        plot.set_data(np.array([1.0, np.nan, 3.0]), np.array([0.0, 1.0, 2.0]))

        with self.assertLogs("widgets.channel_plot", level="WARNING") as logs:
            plot.set_data(np.array([5.0, 6.0, 7.0]), np.array([0.0, 1.0]))

        self.assertIn("does not match time length", "\n".join(logs.output))
        np.testing.assert_equal(plot._channel_data, np.array([1.0, np.nan, 3.0]))
        np.testing.assert_allclose(plot._time_array, np.array([0.0, 1.0, 2.0]))


if __name__ == "__main__":
    unittest.main()
