import base64
import os
import tempfile
import unittest
from pathlib import Path

import numpy as np
from PyQt6.QtGui import QColor
from PyQt6.QtCore import QSizeF

from models.channel import Channel
from models.overlay_instance import OverlayInstance
from models.telemetry_data import TelemetryData
from utils.overlay_setup_config import (
    OverlaySetupError,
    color_from_hex,
    color_to_hex,
    encode_asset,
    load_default_setup,
    overlay_to_dict,
    save_setup,
    setup_from_state,
    validate_setup,
    write_asset,
)


ONE_BY_ONE_PNG = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNk+M9QDwADhgGA"
    "WjR9awAAAABJRU5ErkJggg=="
)


class _FakeProxy:
    def opacity(self):
        return 0.77


class _FakeVideoPlayer:
    def get_overlay_proxy(self, _key):
        return _FakeProxy()

    def get_overlay_geometry(self, _key):
        return {"x": 50.0, "y": 760.0, "width": 220.0, "height": 220.0}

    def get_source_video_size(self):
        return QSizeF(1920, 1080)


class OverlaySetupConfigTest(unittest.TestCase):
    def test_default_setup_loads_and_covers_editable_overlay_types(self):
        setup = load_default_setup()

        self.assertEqual(setup["schema_version"], 2)
        self.assertEqual(setup["canvas"]["space"], "source_video")
        self.assertEqual(setup["global_background"]["color"], "#ebebeb")
        self.assertEqual(setup["global_background"]["opacity"], 0.35)
        self.assertEqual(
            set(setup["overlay_defaults"]),
            {"gauge", "input_hud", "gg", "gps", "bar", "text", "logo"},
        )
        self.assertEqual(
            [item["key"] for item in setup["overlays"]],
            ["gauge", "input_hud", "gg", "gps"],
        )

    def test_default_setup_has_all_serialized_overlay_settings(self):
        setup = load_default_setup()

        for overlay_type, default_config in setup["overlay_defaults"].items():
            overlay = OverlayInstance(f"{overlay_type}_1", overlay_type, overlay_type, object())
            serialized = overlay_to_dict(overlay, video_player=None, include_asset=False)

            self.assertEqual(
                set(default_config["settings"]),
                set(serialized["settings"]),
                overlay_type,
            )
            self.assertEqual(
                set(default_config["background"]),
                {"override", "color", "opacity"},
                overlay_type,
            )

    def test_unsupported_schema_version_is_rejected(self):
        with self.assertRaises(OverlaySetupError):
            validate_setup({"schema_version": 999, "overlays": []})

    def test_legacy_schema_version_is_accepted(self):
        validate_setup({"schema_version": 1, "overlays": []})

    def test_color_helpers_are_stable_hex(self):
        self.assertEqual(color_to_hex(QColor("#F2D86B")), "#f2d86b")
        self.assertEqual(color_from_hex("not-a-color", "#123456").name(), "#123456")

    def test_logo_asset_encode_and_write_round_trip(self):
        with tempfile.TemporaryDirectory() as tmp_dir:
            image_path = Path(tmp_dir) / "logo.png"
            image_path.write_bytes(ONE_BY_ONE_PNG)

            asset = encode_asset(str(image_path))
            output_path = write_asset("logo_asset", asset, Path(tmp_dir) / "decoded")

            self.assertEqual(asset["filename"], "logo.png")
            self.assertEqual(asset["mime_type"], "image/png")
            self.assertEqual(Path(output_path).read_bytes(), ONE_BY_ONE_PNG)

    def test_overlay_to_dict_preserves_text_settings(self):
        overlay = OverlayInstance("text_1", "text", "Text", object())
        overlay.channel = "Oil Temp"
        overlay.text_format = "OIL {value:.1f}"
        overlay.text_color = QColor("#abcdef")
        overlay.text_graph_line_color = QColor("#fedcba")
        overlay.text_graph_min = 10.0
        overlay.text_graph_max = 140.0

        data = overlay_to_dict(overlay, video_player=None)

        self.assertEqual(data["channels"]["primary"], "Oil Temp")
        self.assertEqual(data["settings"]["format"], "OIL {value:.1f}")
        self.assertEqual(data["settings"]["text_color"], "#abcdef")
        self.assertEqual(data["settings"]["graph_line_color"], "#fedcba")
        self.assertEqual(data["settings"]["graph_min"], 10.0)
        self.assertEqual(data["settings"]["graph_max"], 140.0)

    def test_overlay_to_dict_serializes_source_pixel_geometry(self):
        overlay = OverlayInstance("gauge", "gauge", "Gauge", object())

        data = overlay_to_dict(overlay, video_player=_FakeVideoPlayer(), include_asset=False)

        self.assertEqual(data["geometry"]["x"], 50.0)
        self.assertEqual(data["geometry"]["y"], 760.0)
        self.assertEqual(data["geometry"]["width"], 220.0)
        self.assertEqual(data["geometry"]["height"], 220.0)
        self.assertEqual(data["opacity"], 0.77)
        self.assertNotIn("position", data)
        self.assertNotIn("scale", data)

    def test_setup_from_state_serializes_math_channels(self):
        telemetry = TelemetryData()
        telemetry.channels["Speed"] = Channel("Speed", np.array([1.0, 2.0]), "km/h", 1)
        telemetry.add_derived_channel(
            "Speed mph",
            np.array([0.62, 1.24]),
            unit="mph",
            frequency=1,
            overwrite=True,
            formula='ch("Speed") * 0.621371',
            base_channel="Speed",
            references=["Speed"],
        )

        setup = setup_from_state({}, [], video_player=None, telemetry_data=telemetry)

        self.assertEqual(setup["schema_version"], 2)
        self.assertEqual(setup["canvas"]["space"], "source_video")
        self.assertEqual(setup["math_channels"][0]["name"], "Speed mph")
        self.assertEqual(setup["math_channels"][0]["references"], ["Speed"])

    def test_setup_from_state_serializes_global_background(self):
        setup = setup_from_state(
            {},
            [],
            video_player=None,
            global_background=(QColor("#123456"), 0.42),
        )

        self.assertEqual(setup["global_background"]["color"], "#123456")
        self.assertEqual(setup["global_background"]["opacity"], 0.42)

    def test_save_setup_accepts_unknown_optional_fields(self):
        setup = {
            "schema_version": 1,
            "overlays": [],
            "math_channels": [],
            "assets": {},
            "human_note": "editable",
        }
        with tempfile.TemporaryDirectory() as tmp_dir:
            path = Path(tmp_dir) / "setup.json"
            save_setup(path, setup)
            self.assertTrue(path.exists())

    def test_input_hud_setup_reload_preserves_saved_channels(self):
        os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

        from PyQt6.QtWidgets import QApplication

        from views.main_window import MainWindow

        app = QApplication.instance() or QApplication([])
        self.assertIsNotNone(app)
        window = MainWindow()
        setup = {
            "schema_version": 1,
            "math_channels": [],
            "assets": {},
            "overlays": [
                {
                    "key": "input_hud_custom",
                    "type": "input_hud",
                    "title": "Input HUD",
                    "channels": {
                        "throttle": "Driver Throttle",
                        "brake": "Brake Pressure",
                        "steering": "Steering Angle",
                    },
                }
            ],
        }
        try:
            window._replace_overlay_setup(setup, require_telemetry=False)

            overlay = window._overlays["input_hud_custom"]
            self.assertEqual(overlay.input_hud_throttle_channel, "Driver Throttle")
            self.assertEqual(overlay.input_hud_brake_channel, "Brake Pressure")
            self.assertEqual(overlay.input_hud_steering_channel, "Steering Angle")
        finally:
            window.close()
            window.deleteLater()

    def test_setup_reload_preserves_widget_backgrounds(self):
        os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

        from PyQt6.QtWidgets import QApplication

        from views.main_window import MainWindow

        app = QApplication.instance() or QApplication([])
        self.assertIsNotNone(app)
        window = MainWindow()
        setup = {
            "schema_version": 1,
            "math_channels": [],
            "assets": {},
            "overlays": [
                {
                    "key": f"{overlay_type}_custom",
                    "type": overlay_type,
                    "background": {
                        "override": True,
                        "color": "#123456",
                        "opacity": 0.42,
                    },
                }
                for overlay_type in ("text", "gg", "gps")
            ],
        }
        try:
            window._replace_overlay_setup(setup, require_telemetry=False)

            for overlay_type in ("text", "gg", "gps"):
                overlay = window._overlays[f"{overlay_type}_custom"]
                self.assertTrue(overlay.background_override)
                self.assertEqual(overlay.background_color.name(), "#123456")
                self.assertEqual(overlay.background_opacity, 0.42)
                self.assertEqual(overlay.widget._background_color.name(), "#123456")
                self.assertEqual(overlay.widget._background_opacity, 0.42)
        finally:
            window.close()
            window.deleteLater()

    def test_setup_reload_applies_global_background_to_non_overridden_overlay(self):
        os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

        from PyQt6.QtWidgets import QApplication

        from views.main_window import MainWindow

        app = QApplication.instance() or QApplication([])
        self.assertIsNotNone(app)
        window = MainWindow()
        setup = {
            "schema_version": 1,
            "global_background": {
                "color": "#112233",
                "opacity": 0.66,
            },
            "math_channels": [],
            "assets": {},
            "overlays": [
                {
                    "key": "bar_custom",
                    "type": "bar",
                    "background": {
                        "override": False,
                        "color": "#ebebeb",
                        "opacity": 0.35,
                    },
                }
            ],
        }
        try:
            window._replace_overlay_setup(setup, require_telemetry=False)

            overlay = window._overlays["bar_custom"]
            self.assertFalse(overlay.background_override)
            self.assertEqual(window._global_overlay_bg_color.name(), "#112233")
            self.assertEqual(window._global_overlay_bg_opacity, 0.66)
            self.assertEqual(overlay.widget._background_color.name(), "#112233")
            self.assertEqual(overlay.widget._background_opacity, 0.66)
        finally:
            window.close()
            window.deleteLater()

    def test_setup_reload_keeps_disabled_overlay_hidden(self):
        os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

        from PyQt6.QtWidgets import QApplication

        from views.main_window import MainWindow

        app = QApplication.instance() or QApplication([])
        self.assertIsNotNone(app)
        window = MainWindow()
        setup = {
            "schema_version": 1,
            "math_channels": [],
            "assets": {},
            "overlays": [
                {
                    "key": "bar_disabled",
                    "type": "bar",
                    "enabled": False,
                }
            ],
        }
        try:
            window._replace_overlay_setup(setup, require_telemetry=False)

            overlay = window._overlays["bar_disabled"]
            proxy = window._video_player.get_overlay_proxy("bar_disabled")
            self.assertFalse(overlay.enabled)
            self.assertFalse(overlay.widget.isVisible())
            self.assertIsNotNone(proxy)
            self.assertFalse(proxy.isVisible())
        finally:
            window.close()
            window.deleteLater()


if __name__ == "__main__":
    unittest.main()
