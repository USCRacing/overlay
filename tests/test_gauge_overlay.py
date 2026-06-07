import os
import unittest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PyQt6.QtWidgets import QApplication
from PyQt6.QtCore import QAbstractAnimation

from widgets.gauge_overlay import GaugeOverlay


class GaugeOverlayExportTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls._app = QApplication.instance() or QApplication([])

    def test_set_rpm_immediate_clamps_and_bypasses_animation(self):
        widget = GaugeOverlay()
        widget.set_rpm_range(1000, 9000)
        widget.set_rpm(9000)
        self.assertTrue(widget._flash_timer.isActive())

        widget.set_rpm_immediate(12000, frame_time=0.25)

        self.assertEqual(widget._rpm, 9000.0)
        self.assertEqual(widget._needle_angle, widget._angle_for_rpm(9000.0))
        self.assertNotEqual(widget._animation.state(), QAbstractAnimation.State.Running)
        self.assertFalse(widget._flash_timer.isActive())

    def test_set_rpm_immediate_uses_deterministic_flash_phase(self):
        widget = GaugeOverlay()
        widget.set_rpm_range(0, 12000)
        widget.set_shift_range(8000, 10000)

        widget._flash_on = False
        widget.set_rpm_immediate(11000, frame_time=0.25)
        first_phase = widget._flash_on

        widget._flash_on = not first_phase
        widget.set_rpm_immediate(11000, frame_time=0.25)

        self.assertEqual(widget._flash_on, first_phase)

        widget.set_rpm_immediate(11000, frame_time=0.15)
        self.assertNotEqual(widget._flash_on, first_phase)

    def test_set_rpm_immediate_resets_flash_below_redline(self):
        widget = GaugeOverlay()
        widget.set_shift_range(8000, 10000)
        widget._flash_on = False

        widget.set_rpm_immediate(9000, frame_time=0.15)

        self.assertTrue(widget._flash_on)
        self.assertFalse(widget._flash_timer.isActive())


if __name__ == "__main__":
    unittest.main()
