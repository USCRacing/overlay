import os
import unittest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import numpy as np
from PyQt6.QtWidgets import QApplication

from widgets.channel_plot import ChannelPlot
from widgets.multi_channel_plot import MultiChannelPlot


class SyncSelectionClampTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def test_set_selection_window_preserves_width_at_data_tail(self):
        plot = ChannelPlot()
        plot.set_data(np.arange(101, dtype=float), np.linspace(0.0, 100.0, 101))

        start, end = plot.set_selection_window(85.0, 115.0)

        self.assertAlmostEqual(start, 70.0)
        self.assertAlmostEqual(end, 100.0)
        self.assertAlmostEqual(end - start, 30.0)
        self.assertAlmostEqual(plot._selection_width, 30.0)

    def test_region_drag_uses_stored_width_and_shifts_inside_bounds(self):
        plot = ChannelPlot()
        plot.set_data(np.arange(101, dtype=float), np.linspace(0.0, 100.0, 101))
        plot.set_selection_window(0.0, 30.0)
        moved = []
        plot.selection_moved.connect(lambda start, end: moved.append((start, end)))

        plot._selection_region.setRegion((85.0, 100.0))

        self.assertTrue(moved)
        start, end = moved[-1]
        self.assertAlmostEqual(start, 70.0)
        self.assertAlmostEqual(end, 100.0)
        self.assertAlmostEqual(end - start, 30.0)

    def test_multi_plot_emits_actual_clamped_window(self):
        plot = MultiChannelPlot()
        plot.add_channel("Speed", np.arange(101, dtype=float), np.linspace(0.0, 100.0, 101))
        moved = []
        plot.selection_window_moved.connect(lambda start, end: moved.append((start, end)))

        start, end = plot.set_selection_window(85.0, 115.0, emit=True)

        self.assertAlmostEqual(start, 70.0)
        self.assertAlmostEqual(end, 100.0)
        self.assertAlmostEqual(plot.selection_window()[0], 70.0)
        self.assertAlmostEqual(plot.selection_window()[1], 100.0)
        self.assertEqual(len(moved), 1)
        self.assertAlmostEqual(moved[0][0], 70.0)
        self.assertAlmostEqual(moved[0][1], 100.0)

    def test_multi_plot_flushes_coalesced_selection_on_drag_finish(self):
        plot = MultiChannelPlot()
        plot.add_channel("Speed", np.arange(101, dtype=float), np.linspace(0.0, 100.0, 101))
        plot.add_channel("RPM", np.arange(101, dtype=float), np.linspace(0.0, 100.0, 101))
        plot.set_selection_window(0.0, 30.0)

        plot._on_selection_moved(40.0, 70.0)
        follower = plot.get_channel_plot("RPM")
        self.assertNotEqual(tuple(follower._selection_region.getRegion()), (40.0, 70.0))

        plot._on_master_drag_finished()

        start, end = follower._selection_region.getRegion()
        self.assertAlmostEqual(start, 40.0)
        self.assertAlmostEqual(end, 70.0)


if __name__ == "__main__":
    unittest.main()
