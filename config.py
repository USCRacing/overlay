import json
from pathlib import Path


class Config:
    WINDOW_MIN_WIDTH = 1400
    WINDOW_MIN_HEIGHT = 900
    DARK_BG_COLOR = "#111214"
    GRID_COLOR = "#252830"
    TEXT_COLOR = "#f0f2f5"
    ACCENT_COLOR = "#ff6b35"
    GPS_WINDOW_SECONDS = 10
    VIDEO_SYNC_TOLERANCE = 0.1

    DEFAULT_OVERLAY_POSITIONS = {
        "gauge": {"x": 50, "y": 50, "size": 220},
        "gg": {"x": 50, "y": 300, "size": 180},
        "input_hud": {"x": 820, "y": 650, "width": 220, "height": 140},
        "gps": {"x": 50, "y": 650, "size": 180},
    }

    OVERLAY_PRESETS = {
        "default": {
            "gauge": {"visible": True, "position": "bottom_left"},
            "gg": {"visible": True, "position": "top_left"},
            "input_hud": {"visible": True, "position": "bottom_right"},
            "gps": {"visible": True, "position": "bottom_left"},
        },
        "minimal": {
            "gauge": {"visible": True, "position": "bottom_left"},
        },
        "full": {
            "gauge": {"visible": True, "position": "bottom_left"},
            "gg": {"visible": True, "position": "top_left"},
            "input_hud": {"visible": True, "position": "bottom_right"},
            "gps": {"visible": True, "position": "bottom_left"},
        },
    }

    def __init__(self):
        self._custom_settings = {}
        self._load_error = ""

    @property
    def load_error(self):
        return self._load_error

    def get(self, key, default=None):
        if key in self._custom_settings:
            return self._custom_settings[key]
        return getattr(self.__class__, key, default)

    def set(self, key, value):
        self._custom_settings[key] = value

    def get_overlay_position(self, overlay_name):
        positions = self.get("DEFAULT_OVERLAY_POSITIONS", self.DEFAULT_OVERLAY_POSITIONS)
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
        self._load_error = ""
        if not path.exists():
            self._load_error = f"Configuration file does not exist: {path}"
            return False

        try:
            with open(path, "r", encoding="utf-8") as f:
                data = json.load(f)

            if not isinstance(data, dict):
                self._load_error = f"Configuration file must contain a JSON object: {path}"
                return False

            self._custom_settings = data.get("settings", {})
            if "overlay_positions" in data:
                self._custom_settings["overlay_positions"] = data["overlay_positions"]
            return True
        except json.JSONDecodeError as exc:
            self._load_error = f"Configuration file is not valid JSON: {path} ({exc})"
            return False
        except OSError as exc:
            self._load_error = f"Could not read configuration file: {path} ({exc})"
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
