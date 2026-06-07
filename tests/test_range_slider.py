import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PyQt6.QtCore import QPointF, Qt
from PyQt6.QtWidgets import QApplication

from widgets.range_slider import RangeSlider

_APP = None


class _MouseEvent:
    def __init__(self, x, y=14):
        self._position = QPointF(x, y)

    def button(self):
        return Qt.MouseButton.LeftButton

    def position(self):
        return self._position


def _ensure_qapp():
    global _APP
    _APP = QApplication.instance() or _APP or QApplication([])
    return _APP


def _slider(start=0, end=100, minimum=0, maximum=100):
    _ensure_qapp()
    slider = RangeSlider()
    slider.resize(224, 28)
    slider.setRange(minimum, maximum)
    slider.setValues(start, end)
    return slider


def _drag(slider, press_value, move_value):
    slider.mousePressEvent(_MouseEvent(slider._value_to_pos(press_value)))
    slider.mouseMoveEvent(_MouseEvent(slider._value_to_pos(move_value)))
    slider.mouseReleaseEvent(_MouseEvent(slider._value_to_pos(move_value)))


def test_set_values_orders_and_clamps_to_slider_range():
    slider = _slider()
    slider.setRange(0, 100)

    slider.setValues(80, 20)
    assert slider.startValue() == 20
    assert slider.endValue() == 80

    slider.setValues(-50, 150)
    assert slider.startValue() == 0
    assert slider.endValue() == 100


def test_value_to_pixel_round_trip_is_stable():
    slider = _slider(maximum=1000)

    for value in (0, 250, 500, 750, 1000):
        assert slider._pos_to_value(slider._value_to_pos(value)) == value


def test_playhead_value_is_clamped_independently_of_selection():
    slider = _slider(12, 18, 10, 20)

    slider.setPlayheadValue(999)
    assert slider.playheadValue() == 20

    slider.setPlayheadValue(-999)
    assert slider.playheadValue() == 10


def test_zero_width_at_minimum_can_be_widened_right():
    slider = _slider(0, 0)

    _drag(slider, 0, 25)

    assert slider.startValue() == 0
    assert slider.endValue() == 25


def test_set_values_zero_zero_can_be_widened_by_either_handle():
    slider = _slider(0, 0, -100, 100)

    _drag(slider, 0, -25)
    assert slider.startValue() == -25
    assert slider.endValue() == 0

    slider.setValues(0, 0)
    _drag(slider, 0, 25)
    assert slider.startValue() == 0
    assert slider.endValue() == 25


def test_merged_handles_can_be_separated_by_drag_direction():
    slider = _slider(50, 50)

    _drag(slider, 50, 25)
    assert slider.startValue() == 25
    assert slider.endValue() == 50

    slider.setValues(50, 50)
    _drag(slider, 50, 75)
    assert slider.startValue() == 50
    assert slider.endValue() == 75


def test_coincident_hit_test_prefers_side_from_click_position():
    slider = _slider(50, 50)
    handle_x = slider._value_to_pos(50)

    assert slider._hit_test(handle_x - 1) == "start"
    assert slider._hit_test(handle_x + 1) == "end"
    assert slider._hit_test(handle_x) == "range"


def test_active_handle_can_cross_without_being_pinned():
    slider = _slider(40, 60)

    _drag(slider, 40, 80)

    assert slider.startValue() == 60
    assert slider.endValue() == 80
