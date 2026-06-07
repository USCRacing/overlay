import os
import unittest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PyQt6.QtCore import QPointF, Qt
from PyQt6.QtWidgets import QApplication

from widgets.range_slider import RangeSlider


class _MouseEvent:
    def __init__(self, x, y=14):
        self._position = QPointF(x, y)

    def button(self):
        return Qt.MouseButton.LeftButton

    def position(self):
        return self._position


class RangeSliderTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls._app = QApplication.instance() or QApplication([])

    def _slider(self, start=0, end=100, minimum=0, maximum=100):
        slider = RangeSlider()
        slider.resize(224, 28)
        slider.setRange(minimum, maximum)
        slider.setValues(start, end)
        return slider

    def _drag(self, slider, press_value, move_value):
        slider.mousePressEvent(_MouseEvent(slider._value_to_pos(press_value)))
        slider.mouseMoveEvent(_MouseEvent(slider._value_to_pos(move_value)))
        slider.mouseReleaseEvent(_MouseEvent(slider._value_to_pos(move_value)))

    def test_zero_width_at_minimum_can_be_widened_right(self):
        slider = self._slider(0, 0)

        self._drag(slider, 0, 25)

        self.assertEqual(slider.startValue(), 0)
        self.assertEqual(slider.endValue(), 25)

    def test_set_values_zero_zero_can_be_widened_by_either_handle(self):
        slider = self._slider(0, 0, -100, 100)

        self._drag(slider, 0, -25)
        self.assertEqual(slider.startValue(), -25)
        self.assertEqual(slider.endValue(), 0)

        slider.setValues(0, 0)
        self._drag(slider, 0, 25)
        self.assertEqual(slider.startValue(), 0)
        self.assertEqual(slider.endValue(), 25)

    def test_merged_handles_can_be_separated_by_drag_direction(self):
        slider = self._slider(50, 50)

        self._drag(slider, 50, 25)
        self.assertEqual(slider.startValue(), 25)
        self.assertEqual(slider.endValue(), 50)

        slider.setValues(50, 50)
        self._drag(slider, 50, 75)
        self.assertEqual(slider.startValue(), 50)
        self.assertEqual(slider.endValue(), 75)

    def test_coincident_hit_test_prefers_side_from_click_position(self):
        slider = self._slider(50, 50)
        handle_x = slider._value_to_pos(50)

        self.assertEqual(slider._hit_test(handle_x - 1), "start")
        self.assertEqual(slider._hit_test(handle_x + 1), "end")
        self.assertEqual(slider._hit_test(handle_x), "range")

    def test_active_handle_can_cross_without_being_pinned(self):
        slider = self._slider(40, 60)

        self._drag(slider, 40, 80)

        self.assertEqual(slider.startValue(), 60)
        self.assertEqual(slider.endValue(), 80)


if __name__ == "__main__":
    unittest.main()
