import json
from pathlib import Path


class Config:
    WINDOW_MIN_WIDTH = 1400
    WINDOW_MIN_HEIGHT = 900
    DARK_BG_COLOR = "#1a1a1a"
    GRID_COLOR = "#333333"
    TEXT_COLOR = "#ffffff"
    ACCENT_COLOR = "#ff6b35"
    GPS_WINDOW_SECONDS = 10
    VIDEO_SYNC_TOLERANCE = 0.1

    DEFAULT_OVERLAY_POSITIONS = {
        "rpm_gauge": {"x": 50, "y": 50, "size": 200},
        "gg_diagram": {"x": 50, "y": 300, "size": 180},
        "pedal_bar": {"x": 50, "y": 550, "width": 60, "height": 250},
        "gps_track": {"x": 50, "y": 850, "size": 150},
        "speed_display": {"x": 1200, "y": 50, "width": 150, "height": 80},
        "lap_timer": {"x": 1200, "y": 150, "width": 150, "height": 60},
        "throttle_trace": {"x": 300, "y": 700, "width": 400, "height": 150},
        "brake_trace": {"x": 300, "y": 550, "width": 400, "height": 150},
    }

    OVERLAY_PRESETS = {
        "default": {
            "rpm_gauge": {"visible": True, "position": "top_left"},
            "gg_diagram": {"visible": True, "position": "middle_left"},
            "pedal_bar": {"visible": True, "position": "bottom_left"},
            "gps_track": {"visible": True, "position": "bottom_left_corner"},
            "speed_display": {"visible": True, "position": "top_right"},
            "lap_timer": {"visible": True, "position": "top_right"},
        },
        "minimal": {
            "rpm_gauge": {"visible": True, "position": "top_left"},
            "speed_display": {"visible": True, "position": "top_right"},
            "lap_timer": {"visible": True, "position": "top_right"},
        },
        "full": {
            "rpm_gauge": {"visible": True, "position": "top_left"},
            "gg_diagram": {"visible": True, "position": "middle_left"},
            "pedal_bar": {"visible": True, "position": "bottom_left"},
            "gps_track": {"visible": True, "position": "bottom_left_corner"},
            "speed_display": {"visible": True, "position": "top_right"},
            "lap_timer": {"visible": True, "position": "top_right"},
            "throttle_trace": {"visible": True, "position": "bottom_center"},
            "brake_trace": {"visible": True, "position": "bottom_center"},
        },
    }

    def __init__(self):
        self._custom_settings = {}

    def get(self, key, default=None):
        if key in self._custom_settings:
            return self._custom_settings[key]
        return getattr(self.__class__, key, default)

    def set(self, key, value):
        self._custom_settings[key] = value

    def get_overlay_position(self, overlay_name):
        positions = self.get(
            "DEFAULT_OVERLAY_POSITIONS", self.DEFAULT_OVERLAY_POSITIONS
        )
        return positions.get(overlay_name, {"x": 0, "y": 0, "size": 100})

    def set_overlay_position(self, overlay_name, position):
        if "overlay_positions" not in self._custom_settings:
            self._custom_settings["overlay_positions"] = {}
        self._custom_settings["overlay_positions"][overlay_name] = position

    def get_preset(self, preset_name):
        presets = self.get("OVERLAY_PRESETS", self.OVERLAY_PRESETS)
        return presets.get(preset_name, presets.get("default", {}))

    def load(self, path):
        path = Path(path)
        if not path.exists():
            return False

        try:
            with open(path, "r") as f:
                data = json.load(f)

            self._custom_settings = data.get("settings", {})
            if "overlay_positions" in data:
                self._custom_settings["overlay_positions"] = data["overlay_positions"]
            return True
        except (json.JSONDecodeError, IOError):
            return False

    def save(self, path):
        path = Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)

        data = {
            "settings": self._custom_settings,
            "overlay_positions": self._custom_settings.get("overlay_positions", {}),
        }

        with open(path, "w") as f:
            json.dump(data, f, indent=2)

        return True

    def reset_to_defaults(self):
        self._custom_settings = {}

    def to_dict(self):
        return {
            "settings": self._custom_settings,
            "overlay_positions": self._custom_settings.get("overlay_positions", {}),
        }
