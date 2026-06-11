import base64
import json
import mimetypes
import os
from pathlib import Path

from PyQt6.QtGui import QColor


SCHEMA_VERSION = 2
SUPPORTED_SCHEMA_VERSIONS = {1, 2}
DEFAULT_SETUP_PATH = (
    Path(__file__).resolve().parent.parent / "config" / "default_overlay_setup.json"
)


class OverlaySetupError(ValueError):
    pass


def color_to_hex(color):
    return QColor(color).name()


def color_from_hex(value, fallback="#ffffff"):
    color = QColor(value or fallback)
    if not color.isValid():
        return QColor(fallback)
    return color


def load_setup(path):
    try:
        with open(path, "r", encoding="utf-8") as handle:
            data = json.load(handle)
    except OSError as exc:
        raise OverlaySetupError(f"Could not read setup file: {exc}") from exc
    except json.JSONDecodeError as exc:
        raise OverlaySetupError(f"Setup file is not valid JSON: {exc}") from exc

    validate_setup(data)
    return data


def load_default_setup():
    return load_setup(DEFAULT_SETUP_PATH)


def save_setup(path, data):
    validate_setup(data)
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8") as handle:
        json.dump(data, handle, indent=2)
        handle.write("\n")


def validate_setup(data):
    if not isinstance(data, dict):
        raise OverlaySetupError("Setup file must contain a JSON object.")
    version = data.get("schema_version")
    if version not in SUPPORTED_SCHEMA_VERSIONS:
        raise OverlaySetupError(f"Unsupported setup schema version: {version}")
    overlays = data.get("overlays", [])
    if not isinstance(overlays, list):
        raise OverlaySetupError("Setup field 'overlays' must be a list.")
    global_background = data.get("global_background")
    if global_background is not None and not isinstance(global_background, dict):
        raise OverlaySetupError("Setup field 'global_background' must be a JSON object.")
    for index, overlay in enumerate(overlays):
        if not isinstance(overlay, dict):
            raise OverlaySetupError(f"Overlay #{index + 1} must be a JSON object.")
        if not overlay.get("type"):
            raise OverlaySetupError(f"Overlay #{index + 1} is missing a type.")


def encode_asset(path):
    if not path:
        return None
    try:
        with open(path, "rb") as handle:
            payload = base64.b64encode(handle.read()).decode("ascii")
    except OSError:
        return None

    filename = os.path.basename(path)
    mime_type = mimetypes.guess_type(filename)[0] or "application/octet-stream"
    return {
        "filename": filename,
        "mime_type": mime_type,
        "data": payload,
    }


def write_asset(asset_id, asset, output_dir):
    if not asset or not asset.get("data"):
        return ""
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    filename = asset.get("filename") or f"{asset_id}.bin"
    safe_name = "".join(char if char.isalnum() or char in "._-" else "_" for char in filename)
    output_path = output_dir / f"{asset_id}_{safe_name}"
    try:
        payload = base64.b64decode(asset["data"])
        with open(output_path, "wb") as handle:
            handle.write(payload)
    except (OSError, ValueError, TypeError):
        return ""
    return str(output_path)


def base_overlay_defaults(overlay_type):
    defaults = {
        "type": overlay_type,
        "title": title_for_type(overlay_type),
        "enabled": True,
        "position": None,
        "scale": 1.0,
        "opacity": 1.0,
        "channels": {},
        "placement": {
            "anchor": "top_left",
            "padding": [20, 20],
            "relative_to": None,
            "relative_align": "left",
        },
        "background": {
            "override": False,
            "color": "#ebebeb",
            "opacity": 0.35,
        },
        "settings": {},
    }
    return defaults


def title_for_type(overlay_type):
    return {
        "gauge": "Gauge Overlay",
        "gg": "G-G Diagram",
        "gps": "GPS Track",
        "input_hud": "Input HUD",
        "bar": "Bar",
        "text": "Text",
        "logo": "Logo",
    }.get(overlay_type, overlay_type.title())


def overlay_to_dict(overlay, video_player=None, include_asset=True):
    proxy = video_player.get_overlay_proxy(overlay.key) if video_player is not None else None
    geometry = None
    opacity = 1.0
    if video_player is not None:
        current_geometry = video_player.get_overlay_geometry(overlay.key)
        if current_geometry is not None:
            geometry = {
                "x": float(current_geometry["x"]),
                "y": float(current_geometry["y"]),
                "width": float(current_geometry["width"]),
                "height": float(current_geometry["height"]),
            }
    if proxy is not None:
        opacity = float(proxy.opacity())

    data = {
        "key": overlay.key,
        "type": overlay.type,
        "title": overlay.title,
        "enabled": bool(overlay.enabled),
        "geometry": geometry,
        "opacity": opacity,
        "channels": channels_to_dict(overlay),
        "placement": {
            "anchor": overlay.default_anchor,
            "padding": list(overlay.default_padding),
            "relative_to": overlay.default_relative_to,
            "relative_align": getattr(overlay, "default_relative_align", "left"),
        },
        "background": {
            "override": bool(overlay.background_override),
            "color": color_to_hex(overlay.background_color),
            "opacity": float(overlay.background_opacity),
        },
        "settings": settings_to_dict(overlay),
    }

    if overlay.type == "logo" and include_asset:
        asset = encode_asset(getattr(overlay, "logo_path", ""))
        if asset:
            asset_id = f"{overlay.key}_logo"
            data["settings"]["logo_asset_id"] = asset_id
            data["assets"] = {asset_id: asset}

    return data


def channels_to_dict(overlay):
    if overlay.type == "gg":
        return {"x": overlay.channel, "y": overlay.channel_y}
    if overlay.type == "input_hud":
        return {
            "throttle": overlay.input_hud_throttle_channel,
            "brake": overlay.input_hud_brake_channel,
            "steering": overlay.input_hud_steering_channel,
        }
    if overlay.type == "logo":
        return {}
    return {"primary": overlay.channel}


def settings_to_dict(overlay):
    if overlay.type == "text":
        return {
            "format": overlay.text_format,
            "title": overlay.text_title,
            "text_color": color_to_hex(overlay.text_color),
            "text_size": overlay.text_size,
            "title_size": overlay.text_title_size,
            "title_size_overridden": overlay.text_title_size_overridden,
            "show_graph": overlay.text_show_graph,
            "graph_min": overlay.text_graph_min,
            "graph_max": overlay.text_graph_max,
            "graph_line_color": color_to_hex(overlay.text_graph_line_color),
            "graph_show_minor": overlay.text_graph_show_minor,
            "graph_minor_interval": overlay.text_graph_minor_interval,
            "history_seconds": overlay.text_history_seconds,
        }
    if overlay.type == "bar":
        return {
            "orientation": overlay.bar_orientation,
            "min": overlay.bar_min,
            "max": overlay.bar_max,
            "color": color_to_hex(overlay.bar_color),
            "label": overlay.bar_label,
            "show_value": overlay.bar_show_value,
            "value_format": overlay.bar_value_format,
            "width": overlay.bar_width,
            "height": overlay.bar_height,
            "size_overridden": overlay.bar_size_overridden,
        }
    if overlay.type == "logo":
        return {
            "width": overlay.logo_width,
            "height": overlay.logo_height,
            "logo_asset_id": getattr(overlay, "logo_asset_id", None),
        }
    if overlay.type == "input_hud":
        return {
            "history_seconds": overlay.input_hud_history_seconds,
            "steering_degrees_range": overlay.input_hud_steering_degrees_range,
        }
    if overlay.type == "gg":
        return {
            "max_g": overlay.gg_max,
            "show_axes": overlay.gg_show_axes,
            "x_title": overlay.gg_x_title,
            "y_title": overlay.gg_y_title,
            "tail_seconds": overlay.gg_tail_seconds,
            "major_tick": overlay.gg_major_tick,
            "minor_tick": overlay.gg_minor_tick,
            "x_transform": overlay.gg_x_transform,
            "y_transform": overlay.gg_y_transform,
        }
    if overlay.type == "gps":
        return {
            "window_before": overlay.gps_window_before,
            "window_after": overlay.gps_window_after,
            "arrow_size": overlay.gps_arrow_size,
            "speedometer_size": overlay.gps_speedometer_size,
            "speed_label": overlay.gps_speed_label,
        }
    if overlay.type == "gauge":
        return {
            "speed_unit_text": overlay.gauge_speed_unit_text,
            "rpm_label_text": overlay.gauge_rpm_label_text,
            "min_rpm": overlay.gauge_min_rpm,
            "max_rpm": overlay.gauge_max_rpm,
            "minor_tick_rpm": overlay.gauge_minor_tick_rpm,
            "major_tick_rpm": overlay.gauge_major_tick_rpm,
            "label_divisor": overlay.gauge_label_divisor,
            "shift_lights_enabled": overlay.gauge_shift_lights_enabled,
            "shift_start_rpm": overlay.gauge_shift_start_rpm,
            "shift_end_rpm": overlay.gauge_shift_end_rpm,
            "shift_yellow_color": color_to_hex(overlay.gauge_shift_yellow_color),
            "shift_orange_color": color_to_hex(overlay.gauge_shift_orange_color),
            "shift_red_color": color_to_hex(overlay.gauge_shift_red_color),
        }
    return {}


def setup_from_state(
    overlays,
    overlay_order,
    video_player,
    telemetry_data=None,
    global_background=None,
):
    assets = {}
    overlay_items = []
    for key in overlay_order:
        overlay = overlays.get(key)
        if overlay is None:
            continue
        item = overlay_to_dict(overlay, video_player)
        for asset_id, asset in item.pop("assets", {}).items():
            assets[asset_id] = asset
        overlay_items.append(item)

    math_channels = []
    if telemetry_data is not None:
        for name in sorted(telemetry_data.derived_channel_names, key=lambda value: value.lower()):
            definition = telemetry_data.get_derived_channel_definition(name)
            if definition:
                math_channels.append(
                    {
                        "name": definition.get("name", name),
                        "unit": definition.get("unit"),
                        "formula": definition.get("formula"),
                        "base_channel": definition.get("base_channel"),
                        "references": definition.get("references", []),
                    }
                )

    setup = {
        "schema_version": SCHEMA_VERSION,
        "canvas": canvas_to_dict(video_player),
        "math_channels": math_channels,
        "overlays": overlay_items,
        "assets": assets,
    }
    if global_background is not None:
        color, opacity = global_background
        setup["global_background"] = {
            "color": color_to_hex(color),
            "opacity": float(opacity),
        }
    return setup


def canvas_to_dict(video_player):
    if video_player is None:
        return {"space": "source_video", "width": 0, "height": 0}
    size = video_player.get_source_video_size()
    return {
        "space": "source_video",
        "width": float(size.width()),
        "height": float(size.height()),
    }
