import os
import unittest

import numpy as np

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from models.channel import Channel
from models.overlay_instance import OverlayInstance
from models.telemetry_data import TelemetryData
from views.main_window import MainWindow


class DummyWidget:
    def __init__(self):
        self.visible = True

    def setVisible(self, visible):
        self.visible = visible


class ReloadStateTest(unittest.TestCase):
    def test_normalized_export_range_clamps_to_current_video_duration(self):
        self.assertEqual(MainWindow._normalized_export_range(10.0, 50.0, 30.0), (10.0, 30.0))

    def test_normalized_export_range_reseeds_stale_selection_after_shorter_video(self):
        self.assertEqual(MainWindow._normalized_export_range(40.0, 50.0, 30.0), (0.0, 30.0))

    def test_invalid_overlay_references_disable_and_revalidate(self):
        window = MainWindow.__new__(MainWindow)
        window._telemetry_data = TelemetryData()
        window._telemetry_data.channels["Speed"] = Channel(
            "Speed",
            np.array([1.0, 2.0]),
            "km/h",
            1,
        )
        window._channel_map = {"Speed": "Speed"}

        widget = DummyWidget()
        overlay = OverlayInstance("bar_1", "bar", "Oil Temp Bar", widget)
        overlay.channel = "Oil Temp"
        window._overlays = {overlay.key: overlay}

        warnings = MainWindow._disable_invalid_overlay_references(window, set())

        self.assertFalse(overlay.enabled)
        self.assertFalse(widget.visible)
        self.assertIn("Oil Temp", overlay.validation_error)
        self.assertEqual(len(warnings), 1)

        window._telemetry_data.channels["Oil Temp"] = Channel(
            "Oil Temp",
            np.array([90.0, 95.0]),
            "C",
            1,
        )

        warnings = MainWindow._disable_invalid_overlay_references(
            window,
            set(),
            restore_previously_invalid=True,
        )

        self.assertEqual(warnings, [])
        self.assertTrue(overlay.enabled)
        self.assertTrue(widget.visible)
        self.assertEqual(overlay.validation_error, "")

    def test_revalidation_preserves_user_disabled_valid_overlay(self):
        window = MainWindow.__new__(MainWindow)
        window._telemetry_data = TelemetryData()
        window._telemetry_data.channels["Speed"] = Channel(
            "Speed",
            np.array([1.0, 2.0]),
            "km/h",
            1,
        )
        window._channel_map = {"Speed": "Speed"}

        widget = DummyWidget()
        overlay = OverlayInstance("bar_1", "bar", "Speed Bar", widget)
        overlay.channel = "Speed"
        overlay.enabled = False
        widget.visible = False
        window._overlays = {overlay.key: overlay}

        warnings = MainWindow._disable_invalid_overlay_references(
            window,
            set(),
            restore_previously_invalid=True,
        )

        self.assertEqual(warnings, [])
        self.assertFalse(overlay.enabled)
        self.assertFalse(widget.visible)
        self.assertEqual(overlay.validation_error, "")


if __name__ == "__main__":
    unittest.main()
