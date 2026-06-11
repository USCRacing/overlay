import unittest

import numpy as np

from widgets.channel_plot import visible_finite_min_max, visible_time_indices
from widgets.channel_plot import VisiblePlotDataCache, downsample_visible_envelope


class PlotVisibleRangeTest(unittest.TestCase):
    def test_visible_time_indices_include_end_time(self):
        time_array = np.array([0.0, 1.0, 2.0, 3.0, 4.0])

        self.assertEqual(visible_time_indices(time_array, 1.0, 3.0), (1, 4))

    def test_visible_min_max_uses_only_window_slice(self):
        time_array = np.array([0.0, 1.0, 2.0, 3.0, 4.0])
        data = np.array([1000.0, 5.0, -2.0, 9.0, -1000.0])

        self.assertEqual(visible_finite_min_max(data, time_array, 1.0, 3.0), (-2.0, 9.0))

    def test_visible_min_max_ignores_non_finite_values(self):
        time_array = np.array([0.0, 1.0, 2.0, 3.0])
        data = np.array([np.nan, 4.0, np.inf, -1.0])

        self.assertEqual(visible_finite_min_max(data, time_array, 0.0, 3.0), (-1.0, 4.0))

    def test_visible_min_max_returns_none_for_empty_or_out_of_range(self):
        time_array = np.array([1.0, 2.0, 3.0])
        data = np.array([10.0, 20.0, 30.0])

        self.assertIsNone(visible_finite_min_max(data, time_array, 4.0, 5.0))
        self.assertIsNone(visible_finite_min_max(np.array([]), np.array([]), 0.0, 1.0))

    def test_visible_min_max_returns_none_for_invalid_bounds(self):
        time_array = np.array([1.0, 2.0, 3.0])
        data = np.array([10.0, 20.0, 30.0])

        self.assertIsNone(visible_finite_min_max(data, time_array, np.nan, 2.0))
        self.assertIsNone(visible_finite_min_max(data, time_array, 3.0, 2.0))

    def test_visible_plot_cache_downsamples_large_visible_window(self):
        time_array = np.linspace(0.0, 100.0, 10001)
        data = np.sin(time_array)
        cache = VisiblePlotDataCache()
        cache.set_data(data, time_array)

        x_values, y_values = cache.visible_display_data(0.0, 100.0, pixel_width=100)

        self.assertLess(len(x_values), len(time_array))
        self.assertLessEqual(len(x_values), 512)
        self.assertEqual(len(x_values), len(y_values))
        self.assertGreaterEqual(np.nanmax(y_values), 0.99)
        self.assertLessEqual(np.nanmin(y_values), -0.99)

    def test_visible_plot_cache_returns_full_data_for_small_windows_with_nan_gaps(self):
        time_array = np.array([0.0, 1.0, 2.0, 3.0])
        data = np.array([1.0, np.nan, 3.0, 4.0])
        cache = VisiblePlotDataCache()
        cache.set_data(data, time_array)

        x_values, y_values = cache.visible_display_data(0.0, 3.0, pixel_width=100)

        np.testing.assert_allclose(x_values, time_array)
        self.assertEqual(y_values.shape, data.shape)
        self.assertTrue(np.isnan(y_values[1]))

    def test_visible_plot_cache_block_y_bounds_match_window_slice(self):
        time_array = np.arange(10000, dtype=float)
        data = np.full(10000, np.nan)
        data[3000] = -25.0
        data[7000] = 50.0
        cache = VisiblePlotDataCache(block_size=512)
        cache.set_data(data, time_array)

        self.assertEqual(cache.visible_y_bounds(2500.0, 7500.0), (-25.0, 50.0))
        self.assertIsNone(cache.visible_y_bounds(0.0, 100.0))

    def test_downsample_visible_envelope_preserves_empty_bins_as_nan(self):
        time_array = np.arange(8, dtype=float)
        data = np.array([1.0, 2.0, np.nan, np.nan, -5.0, 3.0, 4.0, 5.0])

        _x_values, y_values = downsample_visible_envelope(data, time_array, 0, 8, 4)

        self.assertTrue(np.isnan(y_values).any())
        self.assertIn(-5.0, y_values)
        self.assertIn(5.0, y_values)


if __name__ == "__main__":
    unittest.main()
