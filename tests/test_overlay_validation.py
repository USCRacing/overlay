import os
import unittest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PyQt6.QtWidgets import QApplication

from utils.overlay_validation import (
    OverlayValidationError,
    apply_gg_transform,
    validate_gg_transform,
    validate_value_format,
)
from widgets.bar_overlay import BarOverlay
from widgets.text_overlay import TextOverlay


class OverlayValidationTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls._app = QApplication.instance() or QApplication([])

    def test_value_format_accepts_value_field(self):
        self.assertEqual(validate_value_format("TEMP {value:.1f}"), "TEMP {value:.1f}")

    def test_empty_value_format_uses_default(self):
        self.assertEqual(validate_value_format(""), "{value}")

    def test_value_format_rejects_invalid_format_spec(self):
        with self.assertRaises(OverlayValidationError):
            validate_value_format("{value:.1q}")

    def test_value_format_rejects_unknown_field(self):
        with self.assertRaises(OverlayValidationError):
            validate_value_format("{speed:.1f}")

    def test_gg_transform_accepts_safe_math(self):
        self.assertEqual(validate_gg_transform("sin(x) + 0.25"), "sin(x) + 0.25")

    def test_gg_transform_rejects_unsafe_expression(self):
        with self.assertRaises(OverlayValidationError):
            validate_gg_transform('__import__("os")')

    def test_gg_transform_rejects_unknown_name(self):
        with self.assertRaises(OverlayValidationError):
            validate_gg_transform("speed + 1")

    def test_apply_gg_transform_falls_back_to_input_for_bad_saved_expression(self):
        self.assertEqual(apply_gg_transform(0.5, "speed + 1"), 0.5)

    def test_text_overlay_bad_saved_format_falls_back_to_value(self):
        widget = TextOverlay()
        widget.set_format("{speed:.1f}")
        widget.set_value(42.0, 0.0)

        self.assertEqual(widget._formatted_text(), "42.0")

    def test_bar_overlay_bad_saved_format_falls_back_to_value(self):
        widget = BarOverlay()
        widget.set_value_format("{value:.1q}")
        widget.set_value(42.0)

        self.assertEqual(widget._format_value(), "42.0")


if __name__ == "__main__":
    unittest.main()
