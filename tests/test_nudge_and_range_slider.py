import os
import unittest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PyQt6.QtWidgets import QApplication

from widgets.multi_channel_plot import MultiChannelPlot
from widgets.range_slider import RangeSlider


class NudgeRampTest(unittest.TestCase):
    def test_regular_nudge_uses_graduated_elapsed_ramp(self):
        self.assertEqual(MultiChannelPlot._nudge_step_for_elapsed(0.0, False), 1.0)
        self.assertEqual(MultiChannelPlot._nudge_step_for_elapsed(0.99, False), 1.0)
        self.assertEqual(MultiChannelPlot._nudge_step_for_elapsed(1.0, False), 2.0)
        self.assertEqual(MultiChannelPlot._nudge_step_for_elapsed(2.0, False), 5.0)
        self.assertEqual(MultiChannelPlot._nudge_step_for_elapsed(3.0, False), 10.0)

    def test_shift_nudge_stays_fine_across_hold_duration(self):
        self.assertEqual(MultiChannelPlot._nudge_step_for_elapsed(0.0, True), 0.1)
        self.assertEqual(MultiChannelPlot._nudge_step_for_elapsed(5.0, True), 0.1)


class RangeSliderHitTestTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls._app = QApplication.instance() or QApplication([])

    def _slider(self):
        slider = RangeSlider()
        slider.resize(400, 28)
        slider.setRange(0, 100)
        return slider

    def test_hit_test_picks_nearest_handle_when_handle_thresholds_overlap(self):
        slider = self._slider()
        slider.setValues(40, 42)
        slider.setPlayheadValue(42)

        self.assertEqual(slider._hit_test(slider._value_to_pos(42)), "end")

    def test_hit_test_prefers_handle_over_playhead_at_same_position(self):
        slider = self._slider()
        slider.setValues(50, 50)
        slider.setPlayheadValue(50)

        self.assertEqual(slider._hit_test(slider._value_to_pos(50)), "start")

    def test_hit_test_still_allows_nearby_playhead_selection(self):
        slider = self._slider()
        slider.setValues(40, 42)
        slider.setPlayheadValue(43)

        self.assertEqual(slider._hit_test(slider._value_to_pos(43)), "playhead")


if __name__ == "__main__":
    unittest.main()
