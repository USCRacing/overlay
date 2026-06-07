import unittest

import numpy as np

from widgets.channel_plot import visible_finite_min_max, visible_time_indices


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


if __name__ == "__main__":
    unittest.main()
