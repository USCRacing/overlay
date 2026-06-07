import os

import pytest
from PyQt6.QtWidgets import QApplication

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from widgets.range_slider import RangeSlider


@pytest.fixture(scope="module")
def qapp():
    return QApplication.instance() or QApplication([])


def test_set_values_orders_and_clamps_to_slider_range(qapp):
    slider = RangeSlider()
    slider.setRange(0, 100)

    slider.setValues(80, 20)
    assert slider.startValue() == 20
    assert slider.endValue() == 80

    slider.setValues(-50, 150)
    assert slider.startValue() == 0
    assert slider.endValue() == 100


def test_value_to_pixel_round_trip_is_stable(qapp):
    slider = RangeSlider()
    slider.resize(224, 28)
    slider.setRange(0, 1000)

    for value in (0, 250, 500, 750, 1000):
        assert slider._pos_to_value(slider._value_to_pos(value)) == value


def test_playhead_value_is_clamped_independently_of_selection(qapp):
    slider = RangeSlider()
    slider.setRange(10, 20)
    slider.setValues(12, 18)

    slider.setPlayheadValue(999)
    assert slider.playheadValue() == 20

    slider.setPlayheadValue(-999)
    assert slider.playheadValue() == 10
