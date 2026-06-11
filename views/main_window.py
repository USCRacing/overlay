import copy
import math
import os
import shutil
import tempfile
import threading

import numpy as np
from PyQt6.QtWidgets import (
    QMainWindow,
    QWidget,
    QVBoxLayout,
    QHBoxLayout,
    QPushButton,
    QLabel,
    QFileDialog,
    QCheckBox,
    QStatusBar,
    QToolBar,
    QSplitter,
    QScrollArea,
    QFrame,
    QLineEdit,
    QStackedWidget,
    QComboBox,
    QMessageBox,
    QSizePolicy,
)
from PyQt6.QtCore import Qt, QObject, QThread, pyqtSignal, pyqtSlot
from PyQt6.QtGui import QColor
import qtawesome as qta
import utils.theme as T
from utils.derived_channel import FormulaError, evaluate_formula_samples
from utils.perf import timed
from utils.overlay_validation import (
    apply_gg_transform,
    validate_gg_transform,
    validate_value_format,
)
from utils.overlay_setup_config import (
    OverlaySetupError,
    color_from_hex,
    load_default_setup,
    load_setup,
    save_setup,
    setup_from_state,
    write_asset,
)
from .video_player import VideoPlayer
from .settings_panel import SettingsPanel
from widgets.gauge_overlay import GaugeOverlay
from widgets.gg_diagram import GGDiagram
from widgets.bar_overlay import BarOverlay
from widgets.input_hud import InputHud
from widgets.text_overlay import TextOverlay
from widgets.logo_overlay import LogoOverlay
from widgets.gps_track import GPSTrack
from widgets.multi_channel_plot import MultiChannelPlot
from widgets.channel_selector import NoWheelDoubleSpinBox, filter_channel_names
from models.overlay_instance import OverlayInstance
from .derived_channel_dialog import DerivedChannelDialog
from .export_dialog import ExportDialog
from controllers.export_renderer import (
    build_overlay_snapshot,
    compose_overlay_frame,
    render_export,
    ExportCancelled,
    ExportError,
)


CHANNEL_COLORS = {
    "RPM": (255, 107, 53),  # orange  — accent
    "Speed": (62, 207, 142),  # green
    "Throttle": (62, 207, 142),  # green
    "Brake": (231, 76, 76),  # red
    "Steering": (180, 142, 255),  # purple
    "LatG": (41, 182, 212),  # cyan
    "LonG": (245, 166, 35),  # amber
    "Gear": (139, 144, 158),  # muted gray
}

CHANNEL_PATTERNS = {
    "RPM": ["engine.speed", "engine speed", "rpm"],
    "Speed": ["GPS.Speed", "vehicle speed"],
    "Throttle": ["throttle position", "throttle", "throt", "accel"],
    "Brake": ["brake state", "brake", "brk"],
    "Steering": ["steering", "steer", "steer angle"],
    "LatG": [
        "ecu.y.acceleration",
        "ecu.acceleration.y",
        "lat g",
        "lateral g",
        "acc g lat",
        "latg",
        "lateral acceleration",
    ],
    "LonG": [
        "ecu.x.acceleration",
        "ecu.acceleration.x",
        "lon g",
        "longitudinal g",
        "acc g long",
        "long",
        "longitudinal acceleration",
    ],
    "GPS_Lat": ["gps latitude", "gps lat", "latitude"],
    "GPS_Lon": ["gps longitude", "gps lon", "longitude"],
}


class _ExportFrameRequest:
    def __init__(self, frame_bytes, frame_time, target_width, target_height):
        self.frame_bytes = frame_bytes
        self.frame_time = frame_time
        self.target_width = target_width
        self.target_height = target_height
        self.result = None
        self.error = None
        self.done = threading.Event()


class _ExportWorker(QObject):
    status = pyqtSignal(str)
    progress = pyqtSignal(int)
    succeeded = pyqtSignal(str)
    failed = pyqtSignal(str)
    cancelled = pyqtSignal(str)
    compose_requested = pyqtSignal(object)
    finished = pyqtSignal()

    def __init__(self, video_path, output_path, start_time, end_time, quality, parent=None):
        super().__init__(parent)
        self.video_path = video_path
        self.output_path = output_path
        self.start_time = start_time
        self.end_time = end_time
        self.quality = quality
        self._cancelled = False

    @pyqtSlot()
    def run(self):
        try:
            render_export(
                self.video_path,
                self.output_path,
                self.start_time,
                self.end_time,
                self.quality,
                compose_frame_callback=self._compose_frame,
                progress_callback=self._on_progress,
                status_callback=self.status.emit,
                should_cancel=self._should_cancel,
            )
            self.succeeded.emit(self.output_path)
        except ExportCancelled as exc:
            self.cancelled.emit(str(exc) or "Export cancelled.")
        except ExportError as exc:
            self.failed.emit(str(exc) or "Export failed.")
        except Exception as exc:
            self.failed.emit(f"Unexpected export error: {exc}")
        finally:
            self.finished.emit()

    @pyqtSlot()
    def cancel(self):
        self._cancelled = True

    def _should_cancel(self):
        return self._cancelled

    def _on_progress(self, done, total):
        self.progress.emit(int(done / max(1, total) * 100))

    def _compose_frame(self, frame_bytes, frame_time, target_width, target_height):
        if self._cancelled:
            raise ExportCancelled("Export cancelled")

        request = _ExportFrameRequest(frame_bytes, frame_time, target_width, target_height)
        self.compose_requested.emit(request)
        request.done.wait()

        if request.error is not None:
            raise request.error
        if request.result is None:
            raise ExportError("Export frame composition failed.")
        return request.result


class _ExportUiBridge(QObject):
    def __init__(self, main_window, dialog, output_path, overlay_items, parent=None):
        super().__init__(parent)
        self._main_window = main_window
        self._dialog = dialog
        self._output_path = output_path
        self._overlay_items = overlay_items
        self._terminal = False

    @pyqtSlot(str)
    def set_status(self, message):
        if not self._terminal:
            self._dialog.set_status(message)

    @pyqtSlot(int)
    def set_progress(self, percent):
        if not self._terminal:
            self._dialog.set_progress(percent)

    @pyqtSlot(object)
    def compose_frame_request(self, request):
        try:
            if self._main_window._export_cancelled:
                raise ExportCancelled("Export cancelled")
            request.result = compose_overlay_frame(
                request.frame_bytes,
                request.frame_time,
                request.target_width,
                request.target_height,
                self._overlay_items,
                self._main_window._telemetry_data,
                self._main_window._sync_offset,
                self._main_window._update_overlays_at_time,
            )
        except Exception as exc:
            request.error = exc
        finally:
            request.done.set()

    @pyqtSlot(str)
    def export_succeeded(self, path):
        self._terminal = True
        self._dialog.set_success_mode(f"Export successful. Saved to:\n{path}")

    @pyqtSlot(str)
    def export_failed(self, message):
        self._terminal = True
        self._main_window._delete_export_temp_file(self._output_path)
        self._dialog.set_error_mode(message)

    @pyqtSlot(str)
    def export_cancelled(self, message):
        self._terminal = True
        self._main_window._delete_export_temp_file(self._output_path)
        self._dialog.set_cancelled_mode(message or "Export cancelled.")

    @pyqtSlot()
    def export_finished(self):
        self._main_window._exporting = False
        self._main_window._export_cancelled = False
        self._main_window._export_thread = None
        self._main_window._export_worker = None
        self._main_window._export_bridge = None
        self.deleteLater()


class OverlayAdapter:
    def __init__(
        self,
        overlay,
        video_player,
        get_global_bg,
        set_global_bg,
        apply_global_bg,
        channel_map=None,
        get_channel=None,
    ):
        self._overlay = overlay
        self._video_player = video_player
        self._get_global_bg = get_global_bg
        self._set_global_bg = set_global_bg
        self._apply_global_bg = apply_global_bg
        self._channel_map = channel_map or {}
        self._get_channel = get_channel or (lambda _name: None)

    @property
    def overlay_type(self):
        return self._overlay.type

    @property
    def enabled(self):
        return self._overlay.enabled

    @property
    def position(self):
        geometry = self.geometry
        return (geometry["x"], geometry["y"])

    @property
    def position_pixels(self):
        geometry = self.geometry
        return (geometry["x"], geometry["y"])

    @property
    def geometry(self):
        geometry = self._video_player.get_overlay_geometry(self._overlay.key)
        if geometry is None:
            return {"x": 0.0, "y": 0.0, "width": 1.0, "height": 1.0}
        return geometry

    @property
    def canvas_size(self):
        size = self._video_player.get_source_video_size()
        return (size.width(), size.height())

    @property
    def intrinsic_size(self):
        widget = self._overlay.widget
        size = widget.size() if widget.size().isValid() else widget.sizeHint()
        return (max(1.0, float(size.width())), max(1.0, float(size.height())))

    @property
    def opacity(self):
        proxy = self._video_player.get_overlay_proxy(self._overlay.key)
        return proxy.opacity() if proxy is not None else 1.0

    @property
    def channel(self):
        return self._overlay.channel

    @property
    def channel_x(self):
        return self._overlay.channel

    @property
    def channel_y(self):
        return self._overlay.channel_y

    @property
    def input_hud_throttle_channel(self):
        return self._resolve_channel(self._overlay.input_hud_throttle_channel)

    @property
    def input_hud_brake_channel(self):
        return self._resolve_channel(self._overlay.input_hud_brake_channel)

    @property
    def input_hud_steering_channel(self):
        return self._resolve_channel(self._overlay.input_hud_steering_channel)

    @property
    def input_hud_steering_degrees_range(self):
        return self._overlay.input_hud_steering_degrees_range

    def _resolve_channel(self, channel_or_key):
        if channel_or_key in self._channel_map:
            return self._channel_map[channel_or_key]
        return channel_or_key

    @property
    def text_format(self):
        return self._overlay.text_format

    @property
    def text_title(self):
        return self._overlay.text_title

    @property
    def text_color(self):
        return self._overlay.text_color

    @property
    def text_size(self):
        return self._overlay.text_size

    @property
    def text_title_size(self):
        return self._overlay.text_title_size

    @property
    def text_title_size_overridden(self):
        return self._overlay.text_title_size_overridden

    @property
    def text_show_graph(self):
        return self._overlay.text_show_graph

    @property
    def text_graph_min(self):
        return self._overlay.text_graph_min

    @property
    def text_graph_max(self):
        return self._overlay.text_graph_max

    @property
    def text_graph_line_color(self):
        return self._overlay.text_graph_line_color

    @property
    def text_graph_show_minor(self):
        return self._overlay.text_graph_show_minor

    @property
    def text_graph_minor_interval(self):
        return self._overlay.text_graph_minor_interval

    @property
    def bar_orientation(self):
        return self._overlay.bar_orientation

    @property
    def bar_min(self):
        return self._overlay.bar_min

    @property
    def bar_max(self):
        return self._overlay.bar_max

    @property
    def bar_color(self):
        return self._overlay.bar_color

    @property
    def bar_width(self):
        return self._overlay.bar_width

    @property
    def bar_height(self):
        return self._overlay.bar_height

    @property
    def bar_label(self):
        return self._overlay.bar_label

    @property
    def bar_show_value(self):
        return self._overlay.bar_show_value

    @property
    def bar_value_format(self):
        return self._overlay.bar_value_format

    @property
    def gg_max(self):
        return self._overlay.gg_max

    @property
    def gg_show_axes(self):
        return self._overlay.gg_show_axes

    @property
    def gg_x_title(self):
        return self._overlay.gg_x_title

    @property
    def gg_y_title(self):
        return self._overlay.gg_y_title

    @property
    def gg_tail_seconds(self):
        return self._overlay.gg_tail_seconds

    @property
    def gg_major_tick(self):
        return self._overlay.gg_major_tick

    @property
    def gg_minor_tick(self):
        return self._overlay.gg_minor_tick

    @property
    def gg_x_transform(self):
        return self._overlay.gg_x_transform

    @property
    def gg_y_transform(self):
        return self._overlay.gg_y_transform

    @property
    def gps_window_before(self):
        return self._overlay.gps_window_before

    @property
    def gps_window_after(self):
        return self._overlay.gps_window_after

    @property
    def gps_arrow_size(self):
        return self._overlay.gps_arrow_size

    @property
    def gps_speedometer_size(self):
        return self._overlay.gps_speedometer_size

    @property
    def gps_speed_label(self):
        return self._overlay.gps_speed_label

    @property
    def logo_path(self):
        return self._overlay.logo_path

    @property
    def logo_width(self):
        return self._overlay.logo_width

    @property
    def logo_height(self):
        return self._overlay.logo_height

    @property
    def background_override(self):
        return self._overlay.background_override

    @property
    def background_color(self):
        if self._overlay.background_override:
            return self._overlay.background_color
        return self._get_global_bg()[0]

    @property
    def background_opacity(self):
        if self._overlay.background_override:
            return self._overlay.background_opacity
        return self._get_global_bg()[1]

    @property
    def gauge_speed_unit_text(self):
        return self._overlay.gauge_speed_unit_text

    @property
    def gauge_rpm_label_text(self):
        return self._overlay.gauge_rpm_label_text

    @property
    def gauge_min_rpm(self):
        return self._overlay.gauge_min_rpm

    @property
    def gauge_max_rpm(self):
        return self._overlay.gauge_max_rpm

    @property
    def gauge_minor_tick_rpm(self):
        return self._overlay.gauge_minor_tick_rpm

    @property
    def gauge_major_tick_rpm(self):
        return self._overlay.gauge_major_tick_rpm

    @property
    def gauge_label_divisor(self):
        return self._overlay.gauge_label_divisor

    @property
    def gauge_shift_lights_enabled(self):
        return self._overlay.gauge_shift_lights_enabled

    @property
    def gauge_shift_start_rpm(self):
        return self._overlay.gauge_shift_start_rpm

    @property
    def gauge_shift_end_rpm(self):
        return self._overlay.gauge_shift_end_rpm

    @property
    def gauge_shift_yellow_color(self):
        return self._overlay.gauge_shift_yellow_color

    @property
    def gauge_shift_orange_color(self):
        return self._overlay.gauge_shift_orange_color

    @property
    def gauge_shift_red_color(self):
        return self._overlay.gauge_shift_red_color

    def set_enabled(self, enabled):
        self._overlay.enabled = enabled
        self._overlay.widget.setVisible(enabled)
        self._video_player.refresh_overlay_visibility()

    def set_position(self, x, y):
        geometry = self.geometry
        geometry["x"] = x
        geometry["y"] = y
        self._video_player.set_overlay_geometry(self._overlay.key, geometry)

    def set_geometry(self, x, y, width, height):
        self._video_player.set_overlay_geometry(
            self._overlay.key,
            {"x": x, "y": y, "width": width, "height": height},
        )

    def set_opacity(self, opacity):
        proxy = self._video_player.get_overlay_proxy(self._overlay.key)
        if proxy is None:
            return
        proxy.setOpacity(opacity)

    def set_channel(self, channel_name):
        previous_channel = self._overlay.channel
        self._overlay.channel = channel_name
        if self._overlay.type == "text":
            self._apply_text_channel_defaults(channel_name, previous_channel)
            self._sync_text_widget_settings()

    def set_channel_x(self, channel_name):
        self._overlay.channel = channel_name

    def set_channel_y(self, channel_name):
        self._overlay.channel_y = channel_name

    def set_input_hud_throttle_channel(self, channel_name):
        self._overlay.input_hud_throttle_channel = channel_name

    def set_input_hud_brake_channel(self, channel_name):
        self._overlay.input_hud_brake_channel = channel_name

    def set_input_hud_steering_channel(self, channel_name):
        self._overlay.input_hud_steering_channel = channel_name

    def set_input_hud_steering_degrees_range(self, degrees):
        self._overlay.input_hud_steering_degrees_range = max(1.0, float(degrees))
        if hasattr(self._overlay.widget, "set_steering_degrees_range"):
            self._overlay.widget.set_steering_degrees_range(
                self._overlay.input_hud_steering_degrees_range
            )

    def set_text_format(self, fmt):
        self._overlay.text_format = validate_value_format(fmt)
        if hasattr(self._overlay.widget, "set_format"):
            self._overlay.widget.set_format(self._overlay.text_format)

    def set_text_title(self, title):
        self._overlay.text_title = title or ""
        if hasattr(self._overlay.widget, "set_title"):
            self._overlay.widget.set_title(self._overlay.text_title)

    def set_text_color(self, color):
        self._overlay.text_color = color
        if hasattr(self._overlay.widget, "set_text_color"):
            self._overlay.widget.set_text_color(color)

    def set_text_size(self, size):
        self._overlay.text_size = size
        if hasattr(self._overlay.widget, "set_font_size"):
            self._overlay.widget.set_font_size(size)
        if not getattr(self._overlay, "text_title_size_overridden", False):
            self._overlay.text_title_size = size
            if hasattr(self._overlay.widget, "set_title_font_size"):
                self._overlay.widget.set_title_font_size(size)

    def set_text_title_size(self, size):
        self._overlay.text_title_size = size
        self._overlay.text_title_size_overridden = True
        if hasattr(self._overlay.widget, "set_title_font_size"):
            self._overlay.widget.set_title_font_size(size)

    def set_text_show_graph(self, show):
        self._overlay.text_show_graph = bool(show)
        if hasattr(self._overlay.widget, "set_show_graph"):
            self._overlay.widget.set_show_graph(self._overlay.text_show_graph)
        self._video_player.relayout_overlays()

    def set_text_graph_range(self, min_value, max_value):
        min_value = float(min_value)
        max_value = float(max_value)
        if max_value <= min_value:
            max_value = min_value + 1.0
        self._overlay.text_graph_min = min_value
        self._overlay.text_graph_max = max_value
        if hasattr(self._overlay.widget, "set_graph_range"):
            self._overlay.widget.set_graph_range(min_value, max_value)

    def set_text_graph_line_color(self, color):
        self._overlay.text_graph_line_color = color
        if hasattr(self._overlay.widget, "set_graph_line_color"):
            self._overlay.widget.set_graph_line_color(color)

    def set_text_graph_minor_lines(self, show, interval):
        interval = max(0.000001, float(interval))
        self._overlay.text_graph_show_minor = bool(show)
        self._overlay.text_graph_minor_interval = interval
        if hasattr(self._overlay.widget, "set_minor_lines"):
            self._overlay.widget.set_minor_lines(show, interval)

    def _apply_text_channel_defaults(self, channel_name, previous_channel=None):
        if not channel_name:
            if hasattr(self._overlay.widget, "set_channel_name"):
                self._overlay.widget.set_channel_name("")
            self._overlay.text_graph_range_channel = None
            return
        if (
            previous_channel == channel_name
            and self._overlay.text_graph_range_channel == channel_name
        ):
            return
        resolved_name = self._channel_map.get(channel_name, channel_name)
        if hasattr(self._overlay.widget, "set_channel_name"):
            self._overlay.widget.set_channel_name(channel_name)
        if resolved_name is None:
            return
        channel = self._get_channel(resolved_name)
        try:
            min_value = channel.min_value
            max_value = channel.max_value
        except (AttributeError, ValueError, TypeError):
            return
        if max_value <= min_value:
            max_value = min_value + 1.0
        self._overlay.text_graph_min = min_value
        self._overlay.text_graph_max = max_value
        self._overlay.text_graph_range_channel = channel_name

    def _sync_text_widget_settings(self):
        widget = self._overlay.widget
        if hasattr(widget, "set_title"):
            widget.set_title(self._overlay.text_title)
        if hasattr(widget, "set_channel_name"):
            widget.set_channel_name(self._overlay.channel or "")
        if hasattr(widget, "set_title_font_size"):
            widget.set_title_font_size(self._overlay.text_title_size)
        if hasattr(widget, "set_show_graph"):
            widget.set_show_graph(self._overlay.text_show_graph)
        if hasattr(widget, "set_graph_range"):
            widget.set_graph_range(self._overlay.text_graph_min, self._overlay.text_graph_max)
        if hasattr(widget, "set_graph_line_color"):
            widget.set_graph_line_color(self._overlay.text_graph_line_color)
        if hasattr(widget, "set_minor_lines"):
            widget.set_minor_lines(
                self._overlay.text_graph_show_minor,
                self._overlay.text_graph_minor_interval,
            )
        if hasattr(widget, "set_history_seconds"):
            widget.set_history_seconds(self._overlay.text_history_seconds)

    def set_bar_orientation(self, orientation):
        self._overlay.bar_orientation = orientation
        if hasattr(self._overlay.widget, "set_orientation"):
            self._overlay.widget.set_orientation(orientation)
        if not getattr(self._overlay, "bar_size_overridden", False):
            size = (
                self._overlay.widget.size()
                if self._overlay.widget.size().isValid()
                else self._overlay.widget.sizeHint()
            )
            self._overlay.bar_width = size.width()
            self._overlay.bar_height = size.height()

    def set_bar_range(self, min_value, max_value):
        self._overlay.bar_min = min_value
        self._overlay.bar_max = max_value
        if hasattr(self._overlay.widget, "set_range"):
            self._overlay.widget.set_range(min_value, max_value)

    def set_bar_label(self, label):
        self._overlay.bar_label = label
        if hasattr(self._overlay.widget, "set_label"):
            self._overlay.widget.set_label(label)

    def set_bar_show_value(self, show):
        self._overlay.bar_show_value = show
        if hasattr(self._overlay.widget, "set_show_value"):
            self._overlay.widget.set_show_value(show)

    def set_bar_value_format(self, fmt):
        self._overlay.bar_value_format = validate_value_format(fmt)
        if hasattr(self._overlay.widget, "set_value_format"):
            self._overlay.widget.set_value_format(self._overlay.bar_value_format)

    def set_bar_color(self, color):
        self._overlay.bar_color = color
        if hasattr(self._overlay.widget, "set_color"):
            self._overlay.widget.set_color(color)

    def set_bar_size(self, width, height):
        self._overlay.bar_width = int(width)
        self._overlay.bar_height = int(height)
        self._overlay.bar_size_overridden = True
        if hasattr(self._overlay.widget, "set_size"):
            self._overlay.widget.set_size(width, height)

    def set_gg_max(self, max_g):
        self._overlay.gg_max = max_g
        if self._overlay.gg_major_tick > max_g:
            self._overlay.gg_major_tick = max_g
        if self._overlay.gg_minor_tick > max_g:
            self._overlay.gg_minor_tick = max_g
        if hasattr(self._overlay.widget, "set_max_g"):
            self._overlay.widget.set_max_g(max_g)
        if hasattr(self._overlay.widget, "set_radial_ticks"):
            self._overlay.widget.set_radial_ticks(
                self._overlay.gg_major_tick,
                self._overlay.gg_minor_tick,
            )

    def set_gg_axis_visibility(self, show_axes):
        self._overlay.gg_show_axes = show_axes
        if hasattr(self._overlay.widget, "set_axis_visibility"):
            self._overlay.widget.set_axis_visibility(show_axes)

    def set_gg_titles(self, x_title, y_title):
        self._overlay.gg_x_title = x_title
        self._overlay.gg_y_title = y_title
        if hasattr(self._overlay.widget, "set_axis_titles"):
            self._overlay.widget.set_axis_titles(x_title, y_title)

    def set_gg_tail_seconds(self, seconds):
        self._overlay.gg_tail_seconds = max(0.0, float(seconds))
        if hasattr(self._overlay.widget, "set_tail_seconds"):
            self._overlay.widget.set_tail_seconds(self._overlay.gg_tail_seconds)

    def set_gg_radial_ticks(self, major_tick, minor_tick):
        max_g = max(0.5, float(self._overlay.gg_max))
        self._overlay.gg_major_tick = max(0.1, min(max_g, float(major_tick)))
        self._overlay.gg_minor_tick = max(0.1, min(max_g, float(minor_tick)))
        if hasattr(self._overlay.widget, "set_radial_ticks"):
            self._overlay.widget.set_radial_ticks(
                self._overlay.gg_major_tick,
                self._overlay.gg_minor_tick,
            )

    def set_gg_transforms(self, x_transform, y_transform):
        validated_x = validate_gg_transform(x_transform)
        validated_y = validate_gg_transform(y_transform)
        self._overlay.gg_x_transform = validated_x
        self._overlay.gg_y_transform = validated_y

    def set_gps_window(self, before_seconds, after_seconds):
        self._overlay.gps_window_before = float(before_seconds)
        self._overlay.gps_window_after = float(after_seconds)
        if hasattr(self._overlay.widget, "set_time_window_bounds"):
            self._overlay.widget.set_time_window_bounds(
                self._overlay.gps_window_before,
                self._overlay.gps_window_after,
            )

    def set_gps_arrow_size(self, size):
        self._overlay.gps_arrow_size = max(35, min(140, int(size)))
        if hasattr(self._overlay.widget, "set_arrow_size"):
            self._overlay.widget.set_arrow_size(self._overlay.gps_arrow_size)

    def set_gps_speedometer_size(self, size):
        self._overlay.gps_speedometer_size = max(60, min(160, int(size)))
        if hasattr(self._overlay.widget, "set_speedometer_size"):
            self._overlay.widget.set_speedometer_size(self._overlay.gps_speedometer_size)

    def set_gps_speed_label(self, text):
        self._overlay.gps_speed_label = text if text else "km/h"
        if hasattr(self._overlay.widget, "set_speed_label"):
            self._overlay.widget.set_speed_label(self._overlay.gps_speed_label)

    def set_logo_path(self, path):
        self._overlay.logo_path = path or ""
        if hasattr(self._overlay.widget, "set_logo_path"):
            self._overlay.widget.set_logo_path(self._overlay.logo_path)
        if self._overlay.logo_path and hasattr(self._overlay.widget, "default_logo_size"):
            size = self._overlay.widget.default_logo_size()
            self.set_logo_size(size.width(), size.height())

    def set_logo_size(self, width, height):
        self._overlay.logo_width = max(40, int(width))
        self._overlay.logo_height = max(30, int(height))
        if hasattr(self._overlay.widget, "set_logo_size"):
            self._overlay.widget.set_logo_size(self._overlay.logo_width, self._overlay.logo_height)
        self._video_player.relayout_overlays()

    def set_gauge_speed_unit_text(self, text):
        self._overlay.gauge_speed_unit_text = text if text else "km/h"
        if hasattr(self._overlay.widget, "set_speed_unit_text"):
            self._overlay.widget.set_speed_unit_text(self._overlay.gauge_speed_unit_text)

    def set_gauge_rpm_label_text(self, text):
        self._overlay.gauge_rpm_label_text = text if text else "RPM \u00d7 100"
        if hasattr(self._overlay.widget, "set_rpm_label_text"):
            self._overlay.widget.set_rpm_label_text(self._overlay.gauge_rpm_label_text)

    def set_gauge_rpm_range(self, min_rpm, max_rpm):
        self._overlay.gauge_min_rpm = int(min_rpm)
        self._overlay.gauge_max_rpm = max(self._overlay.gauge_min_rpm + 100, int(max_rpm))
        self._overlay.gauge_shift_start_rpm = min(
            self._overlay.gauge_shift_start_rpm,
            self._overlay.gauge_max_rpm - 1,
        )
        self._overlay.gauge_shift_end_rpm = min(
            max(
                self._overlay.gauge_shift_end_rpm,
                self._overlay.gauge_shift_start_rpm + 1,
            ),
            self._overlay.gauge_max_rpm,
        )
        if hasattr(self._overlay.widget, "set_rpm_range"):
            self._overlay.widget.set_rpm_range(
                self._overlay.gauge_min_rpm, self._overlay.gauge_max_rpm
            )

    def set_gauge_tick_steps(self, minor_rpm, major_rpm):
        self._overlay.gauge_minor_tick_rpm = max(1, int(minor_rpm))
        self._overlay.gauge_major_tick_rpm = max(self._overlay.gauge_minor_tick_rpm, int(major_rpm))
        if hasattr(self._overlay.widget, "set_tick_steps"):
            self._overlay.widget.set_tick_steps(
                self._overlay.gauge_minor_tick_rpm,
                self._overlay.gauge_major_tick_rpm,
            )

    def set_gauge_label_divisor(self, divisor):
        self._overlay.gauge_label_divisor = max(1, int(divisor))
        if hasattr(self._overlay.widget, "set_label_divisor"):
            self._overlay.widget.set_label_divisor(self._overlay.gauge_label_divisor)

    def set_gauge_shift_lights_enabled(self, enabled):
        self._overlay.gauge_shift_lights_enabled = enabled
        if hasattr(self._overlay.widget, "set_shift_lights_enabled"):
            self._overlay.widget.set_shift_lights_enabled(enabled)

    def set_gauge_shift_range(self, start_rpm, end_rpm):
        self._overlay.gauge_shift_start_rpm = min(
            max(0, int(start_rpm)), self._overlay.gauge_max_rpm - 1
        )
        self._overlay.gauge_shift_end_rpm = min(
            max(int(end_rpm), self._overlay.gauge_shift_start_rpm + 1),
            self._overlay.gauge_max_rpm,
        )
        if hasattr(self._overlay.widget, "set_shift_range"):
            self._overlay.widget.set_shift_range(
                self._overlay.gauge_shift_start_rpm,
                self._overlay.gauge_shift_end_rpm,
            )

    def set_gauge_shift_color(self, role, color):
        attr = f"gauge_shift_{role}_color"
        if not hasattr(self._overlay, attr):
            return
        setattr(self._overlay, attr, color)
        if hasattr(self._overlay.widget, "set_shift_colors"):
            self._overlay.widget.set_shift_colors(
                yellow=self._overlay.gauge_shift_yellow_color,
                orange=self._overlay.gauge_shift_orange_color,
                red=self._overlay.gauge_shift_red_color,
            )

    def set_background_override(self, enabled):
        self._overlay.background_override = enabled
        if enabled:
            self._overlay.apply_background(
                self._overlay.background_color, self._overlay.background_opacity
            )
        else:
            self._overlay.apply_background(*self._get_global_bg())

    def set_background_color(self, color):
        if self._overlay.background_override:
            self._overlay.background_color = color
            self._overlay.apply_background(color, self._overlay.background_opacity)
        else:
            self._set_global_bg(color, self._get_global_bg()[1])
            self._apply_global_bg()

    def set_background_opacity(self, opacity):
        if self._overlay.background_override:
            self._overlay.background_opacity = opacity
            self._overlay.apply_background(self._overlay.background_color, opacity)
        else:
            self._set_global_bg(self._get_global_bg()[0], opacity)
            self._apply_global_bg()


class MainWindow(QMainWindow):
    def __init__(self, config=None):
        super().__init__()
        self._config = config
        self._telemetry_data = None
        self._video_path = None
        self._ld_path = None
        self._sync_offset = 0.0
        self._channel_map = {}
        self._time_array = None
        self._overlays = {}
        self._overlay_order = []
        self._overlay_type_counters = {}
        self._active_overlay_channels = None
        self._startup_setup_warning = None
        self._default_setup = self._load_default_overlay_setup()
        self._setup_asset_dir = tempfile.mkdtemp(prefix="telemetry_overlay_assets_")
        self._global_overlay_bg_color = QColor(235, 235, 235)
        self._global_overlay_bg_opacity = 0.35
        self._edit_overlay_key = None
        self._edit_original_pos = None
        self._selection_start = 0.0
        self._selection_end = 0.0
        self._selection_updating = False
        self._resume_after_drag = False
        self._export_cancelled = False
        self._exporting = False
        self._export_thread = None
        self._export_worker = None
        self._export_bridge = None
        self._setup_ui()
        if self._startup_setup_warning:
            QMessageBox.warning(self, "Overlay Setup", self._startup_setup_warning)
        if config:
            self.setMinimumSize(config.WINDOW_MIN_WIDTH, config.WINDOW_MIN_HEIGHT)
        else:
            self.setMinimumSize(1400, 900)

    def _load_default_overlay_setup(self):
        try:
            return load_default_setup()
        except OverlaySetupError as exc:
            self._startup_setup_warning = str(exc)
            return {
                "schema_version": 1,
                "overlay_defaults": {},
                "math_channels": [],
                "overlays": [],
                "assets": {},
            }

    def closeEvent(self, event):
        if self._setup_asset_dir:
            shutil.rmtree(self._setup_asset_dir, ignore_errors=True)
            self._setup_asset_dir = None
        super().closeEvent(event)

    # ------------------------------------------------------------------
    # Helpers for building consistent section cards
    # ------------------------------------------------------------------
    @staticmethod
    def _make_section_header(title: str) -> QLabel:
        lbl = QLabel(title.upper())
        lbl.setStyleSheet(
            f"color: {T.TEXT_MUTED}; font-size: 10px; font-weight: 600;"
            f" letter-spacing: 0.8px; padding: 0; margin: 0;"
        )
        return lbl

    @staticmethod
    def _make_divider() -> QFrame:
        line = QFrame()
        line.setFrameShape(QFrame.Shape.HLine)
        line.setFixedHeight(1)
        line.setStyleSheet(f"background-color: {T.BORDER_SUBTLE}; border: none;")
        return line

    @staticmethod
    def _make_card(layout_spacing: int = 8) -> tuple:
        """Return (card_widget, card_layout) with surface styling."""
        card = QWidget()
        card.setStyleSheet(
            f"QWidget {{ background-color: {T.BG_PANEL};"
            f" border: 1px solid {T.BORDER_SUBTLE};"
            f" border-radius: {T.RADIUS_MD}px; }}"
        )
        layout = QVBoxLayout(card)
        layout.setContentsMargins(12, 10, 12, 10)
        layout.setSpacing(layout_spacing)
        return card, layout

    @staticmethod
    def _icon(name, color=None):
        try:
            return qta.icon(
                name,
                color=color or T.TEXT_SECONDARY,
                color_active=color or T.TEXT_PRIMARY,
            )
        except Exception:
            return None

    def _make_toolbar_button(self, text, icon_name=None, accent=False):
        button = QPushButton(text)
        button.setFixedHeight(T.CONTROL_HEIGHT_SM)
        button.setProperty("toolbar", True)
        if accent:
            button.setProperty("accent", True)
        icon = self._icon(icon_name, T.TEXT_ON_ACCENT if accent else None) if icon_name else None
        if icon:
            button.setIcon(icon)
        return button

    def _setup_ui(self):
        self.setWindowTitle("Telemetry Overlay")

        # ---- Toolbar ------------------------------------------------
        toolbar = QToolBar("Main Toolbar")
        toolbar.setMovable(False)
        self.addToolBar(toolbar)

        spacer_left = QWidget()
        spacer_left.setFixedWidth(4)
        toolbar.addWidget(spacer_left)

        toolbar.setStyleSheet(
            f"QToolBar {{ background-color: {T.BG_APP}; border: none;"
            f" border-bottom: 1px solid {T.BORDER_SUBTLE}; spacing: {T.SPACING_MD}px;"
            f" padding: {T.SPACING_SM}px {T.SPACING_MD}px; }}"
            f"QToolBar::separator {{ background-color: {T.BORDER_SUBTLE}; width: 1px;"
            f" margin: {T.SPACING_SM}px {T.SPACING_MD}px; }}"
        )

        ld_button = self._make_toolbar_button("LD File", "fa5s.file-alt")
        ld_button.clicked.connect(lambda: self.load_ld_file())
        toolbar.addWidget(ld_button)

        video_button = self._make_toolbar_button("Video File", "fa5s.video")
        video_button.clicked.connect(lambda: self.load_video_file())
        toolbar.addWidget(video_button)

        parse_button = self._make_toolbar_button("Parse", "fa5s.play")
        parse_button.clicked.connect(lambda: self.parse_data())
        toolbar.addWidget(parse_button)

        self._math_channel_button = self._make_toolbar_button("Math", "fa5s.calculator")
        self._math_channel_button.setEnabled(False)
        self._math_channel_button.setToolTip("Parse telemetry data before creating math channels.")
        self._math_channel_button.clicked.connect(lambda: self.open_derived_channel_dialog())
        toolbar.addWidget(self._math_channel_button)

        save_setup_button = self._make_toolbar_button("Save Setup", "fa5s.save")
        save_setup_button.clicked.connect(self.save_overlay_setup)
        toolbar.addWidget(save_setup_button)

        load_setup_button = self._make_toolbar_button("Load Setup", "fa5s.folder-open")
        load_setup_button.clicked.connect(self.load_overlay_setup)
        toolbar.addWidget(load_setup_button)

        reset_setup_button = self._make_toolbar_button("Reset Setup", "fa5s.undo")
        reset_setup_button.clicked.connect(self.reset_overlay_setup)
        toolbar.addWidget(reset_setup_button)

        sep = QWidget()
        sep.setFixedWidth(1)
        sep.setStyleSheet(f"background: {T.BORDER_SUBTLE};")
        sep.setFixedHeight(20)
        toolbar.addWidget(sep)

        export_button = self._make_toolbar_button("Export", "fa5s.file-export", accent=True)
        export_button.clicked.connect(lambda: self.export_video())
        toolbar.addWidget(export_button)

        # Sync readout in toolbar (right-aligned)
        toolbar.addSeparator()
        toolbar_stretch = QWidget()
        toolbar_stretch.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)
        toolbar.addWidget(toolbar_stretch)

        sync_group = QWidget()
        sync_group.setStyleSheet("background: transparent; border: none;")
        sync_layout = QHBoxLayout(sync_group)
        sync_layout.setContentsMargins(0, 0, 0, 0)
        sync_layout.setSpacing(6)
        sync_label = QLabel("Sync")
        sync_label.setStyleSheet(
            f"color: {T.TEXT_SECONDARY}; font-size: 11px; background: transparent;"
        )
        sync_layout.addWidget(sync_label)
        self._sync_spin = NoWheelDoubleSpinBox()
        self._sync_spin.setRange(-99999.0, 99999.0)
        self._sync_spin.setDecimals(3)
        self._sync_spin.setSingleStep(0.001)
        self._sync_spin.setFixedWidth(86)
        self._sync_spin.setToolTip("Telemetry time offset. Edit for fine sync changes.")
        self._sync_spin.valueChanged.connect(self._on_sync_spin_changed)
        self._sync_spin.setStyleSheet(
            f"QDoubleSpinBox {{ background-color: {T.BG_INPUT};"
            f" border: 1px solid {T.BORDER_SUBTLE}; border-radius: {T.RADIUS_SM}px;"
            f" color: {T.TEXT_PRIMARY}; padding: 2px 6px; }}"
            f"QDoubleSpinBox:focus {{ border-color: {T.ACCENT}; }}"
        )
        sync_layout.addWidget(self._sync_spin)
        sync_unit = QLabel("s")
        sync_unit.setStyleSheet(
            f"color: {T.TEXT_SECONDARY}; font-size: 11px; background: transparent;"
        )
        sync_layout.addWidget(sync_unit)
        toolbar.addWidget(sync_group)

        # ---- Central area -------------------------------------------
        central_widget = QWidget()
        self.setCentralWidget(central_widget)

        main_layout = QHBoxLayout(central_widget)
        main_layout.setContentsMargins(0, 0, 0, 0)
        main_layout.setSpacing(0)

        content_splitter = QSplitter(Qt.Orientation.Horizontal)
        content_splitter.setHandleWidth(1)

        # ---- Center column ------------------------------------------
        center_widget = QWidget()
        center_widget.setStyleSheet(f"background-color: {T.BG_APP};")
        center_layout = QVBoxLayout(center_widget)
        center_layout.setContentsMargins(12, 12, 12, 12)
        center_layout.setSpacing(10)

        self._video_player = VideoPlayer()
        self._video_player.position_changed.connect(self._on_position_changed)
        self._video_player.duration_changed.connect(self._on_video_duration_changed)
        self._video_player.selection_changed.connect(self._on_video_selection_changed)
        self._video_player.overlay_position_changed.connect(self._on_overlay_position_changed)
        center_layout.addWidget(self._video_player, stretch=2)

        # Plots section
        plots_container = QWidget()
        plots_container.setStyleSheet(
            f"QWidget {{ background-color: {T.BG_PANEL};"
            f" border: 1px solid {T.BORDER_SUBTLE};"
            f" border-radius: {T.RADIUS_MD}px; }}"
        )
        plots_outer = QVBoxLayout(plots_container)
        plots_outer.setContentsMargins(0, 0, 0, 0)
        plots_outer.setSpacing(0)

        plots_header = QWidget()
        plots_header.setFixedHeight(34)
        plots_header.setStyleSheet(
            f"background-color: {T.BG_SURFACE}; border: none;"
            f" border-bottom: 1px solid {T.BORDER_SUBTLE};"
            f" border-top-left-radius: {T.RADIUS_MD}px;"
            f" border-top-right-radius: {T.RADIUS_MD}px;"
        )
        plots_header_layout = QHBoxLayout(plots_header)
        plots_header_layout.setContentsMargins(12, 0, 12, 0)
        plots_title = QLabel("TELEMETRY PLOTS")
        plots_title.setStyleSheet(
            f"color: {T.TEXT_MUTED}; font-size: 10px; font-weight: 600;"
            f" letter-spacing: 0.8px; background: transparent; border: none;"
        )
        plots_header_layout.addWidget(plots_title)
        plots_header_layout.addStretch()
        plots_hint = QLabel("← → to nudge sync  ·  Shift for fine steps")
        plots_hint.setStyleSheet(
            f"color: {T.TEXT_DISABLED}; font-size: 10px; background: transparent; border: none;"
        )
        plots_header_layout.addWidget(plots_hint)
        plots_outer.addWidget(plots_header)

        self._multi_plot = MultiChannelPlot()
        plots_body = QWidget()
        plots_body.setStyleSheet("background: transparent; border: none;")
        plots_body_layout = QVBoxLayout(plots_body)
        plots_body_layout.setContentsMargins(0, 0, 0, 0)
        plots_body_layout.setSpacing(0)
        plots_body_layout.addWidget(self._multi_plot)
        plots_outer.addWidget(plots_body, stretch=1)

        self._multi_plot.time_clicked.connect(self._on_plot_time_clicked)
        self._multi_plot.selection_window_moved.connect(self._on_plot_selection_moved)
        self._multi_plot.selection_drag_started.connect(self._on_plot_drag_started)
        self._multi_plot.selection_drag_finished.connect(self._on_plot_drag_finished)

        center_layout.addWidget(plots_container, stretch=1)
        content_splitter.addWidget(center_widget)

        # ---- Right panel -------------------------------------------
        right_widget = QWidget()
        right_widget.setMinimumWidth(T.PANEL_WIDTH)
        right_widget.setMaximumWidth(420)
        right_widget.setStyleSheet(
            f"background-color: {T.BG_PANEL}; border-left: 1px solid {T.BORDER_SUBTLE};"
        )
        right_layout = QVBoxLayout(right_widget)
        right_layout.setContentsMargins(0, 0, 0, 0)
        right_layout.setSpacing(0)

        self._right_stack = QStackedWidget()
        self._right_stack.setStyleSheet("background: transparent; border: none;")
        right_layout.addWidget(self._right_stack)

        # ---- Default panel (overlays + session + channels) ----------
        self._default_panel = QWidget()
        self._default_panel.setStyleSheet("background: transparent; border: none;")
        self._default_layout = QVBoxLayout(self._default_panel)
        self._default_layout.setContentsMargins(0, 0, 0, 0)
        self._default_layout.setSpacing(0)

        # -- Overlays section --
        overlays_section = QWidget()
        overlays_section.setStyleSheet("background: transparent; border: none;")
        overlays_vbox = QVBoxLayout(overlays_section)
        overlays_vbox.setContentsMargins(14, 14, 14, 10)
        overlays_vbox.setSpacing(8)

        ov_header = QHBoxLayout()
        ov_header.addWidget(self._make_section_header("Overlays"))
        ov_header.addStretch()
        self._overlay_type_combo = QComboBox()
        self._overlay_type_combo.addItem("Gauge Overlay", "gauge")
        self._overlay_type_combo.addItem("G-G Diagram", "gg")
        self._overlay_type_combo.addItem("GPS Track", "gps")
        self._overlay_type_combo.addItem("Input HUD", "input_hud")
        self._overlay_type_combo.addItem("Bar", "bar")
        self._overlay_type_combo.addItem("Text", "text")
        self._overlay_type_combo.addItem("Logo", "logo")
        self._overlay_type_combo.setFixedHeight(T.CONTROL_HEIGHT_SM)
        self._add_overlay_button = QPushButton("Add")
        self._add_overlay_button.setFixedHeight(T.CONTROL_HEIGHT_SM)
        icon = self._icon("fa5s.plus")
        if icon:
            self._add_overlay_button.setIcon(icon)
        self._add_overlay_button.clicked.connect(self._add_overlay_from_selector)
        ov_header.addWidget(self._overlay_type_combo)
        ov_header.addWidget(self._add_overlay_button)
        overlays_vbox.addLayout(ov_header)

        self._overlay_checkboxes = {}
        self._overlay_edit_buttons = {}
        self._overlay_list_container = QWidget()
        self._overlay_list_container.setStyleSheet("background: transparent; border: none;")
        self._overlay_list_layout = QVBoxLayout(self._overlay_list_container)
        self._overlay_list_layout.setContentsMargins(0, 0, 0, 0)
        self._overlay_list_layout.setSpacing(4)
        overlays_vbox.addWidget(self._overlay_list_container)
        self._default_layout.addWidget(overlays_section)
        self._default_layout.addWidget(self._make_divider())

        # -- Session info section --
        info_section = QWidget()
        info_section.setStyleSheet("background: transparent; border: none;")
        info_vbox = QVBoxLayout(info_section)
        info_vbox.setContentsMargins(14, 10, 14, 10)
        info_vbox.setSpacing(6)

        info_hdr = QHBoxLayout()
        info_hdr.addWidget(self._make_section_header("Session"))
        info_hdr.addStretch()
        self._info_toggle_button = QPushButton("Less")
        self._info_toggle_button.setProperty("flat", True)
        self._info_toggle_button.setStyleSheet(
            f"QPushButton {{ background: transparent; border: none; color: {T.TEXT_MUTED};"
            f" font-size: 10px; padding: 0; }}"
            f"QPushButton:hover {{ color: {T.TEXT_PRIMARY}; }}"
        )
        self._info_toggle_button.clicked.connect(self._toggle_info)
        info_hdr.addWidget(self._info_toggle_button)
        info_vbox.addLayout(info_hdr)

        self._info_label = QLabel("No data loaded")
        self._info_label.setWordWrap(True)
        self._info_label.setStyleSheet(
            f"color: {T.TEXT_SECONDARY}; font-size: 11px; line-height: 1.5;"
        )
        self._info_expanded = True
        info_vbox.addWidget(self._info_label)
        self._default_layout.addWidget(info_section)
        self._default_layout.addWidget(self._make_divider())

        # -- Channels section --
        self._channels_group = QWidget()
        self._channels_group.setStyleSheet("background: transparent; border: none;")
        self._channels_group.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Maximum)
        channels_vbox = QVBoxLayout(self._channels_group)
        channels_vbox.setContentsMargins(14, 6, 14, 8)
        channels_vbox.setSpacing(5)
        channels_vbox.addWidget(self._make_section_header("Channels"))

        self._channel_search = QLineEdit()
        self._channel_search.setPlaceholderText("Search channels…")
        self._channel_search.setFixedHeight(T.CONTROL_HEIGHT_SM)
        self._channel_search.textChanged.connect(self._apply_channel_filter)
        channels_vbox.addWidget(self._channel_search)

        self._channels_scroll = QScrollArea()
        self._channels_scroll.setWidgetResizable(True)
        self._channels_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self._channels_scroll.setFrameShape(QFrame.Shape.NoFrame)
        self._channels_scroll.setStyleSheet("background: transparent; border: none;")

        self._channels_content = QWidget()
        self._channels_content.setStyleSheet("background: transparent;")
        self._channels_content_layout = QVBoxLayout(self._channels_content)
        self._channels_content_layout.setContentsMargins(0, 0, 0, 0)
        self._channels_content_layout.setSpacing(2)
        self._channels_content_layout.addStretch()

        self._channels_scroll.setWidget(self._channels_content)
        channels_vbox.addWidget(self._channels_scroll, stretch=1)

        self._channel_checkboxes = {}
        self._all_channel_names = []
        self._default_layout.addWidget(self._channels_group)
        self._channels_layout_index = self._default_layout.count() - 1
        self._default_layout.addStretch(1)
        self._channels_spacer_index = self._default_layout.count() - 1

        self._right_stack.addWidget(self._default_panel)

        # ---- Edit panel -------------------------------------------
        self._edit_panel = QWidget()
        self._edit_panel.setStyleSheet("background: transparent; border: none;")
        edit_layout = QVBoxLayout(self._edit_panel)
        edit_layout.setContentsMargins(0, 0, 0, 0)
        edit_layout.setSpacing(0)

        # Edit panel header bar
        edit_header = QWidget()
        edit_header.setFixedHeight(44)
        edit_header.setStyleSheet(
            f"background-color: {T.BG_SURFACE};"
            f" border-bottom: 1px solid {T.BORDER_SUBTLE}; border: none;"
        )
        edit_header_layout = QHBoxLayout(edit_header)
        edit_header_layout.setContentsMargins(12, 0, 12, 0)
        self._edit_back_button = QPushButton("Back")
        self._edit_back_button.setFixedHeight(T.CONTROL_HEIGHT_SM)
        icon = self._icon("fa5s.arrow-left")
        if icon:
            self._edit_back_button.setIcon(icon)
        self._edit_back_button.setStyleSheet(
            f"QPushButton {{ background: transparent; border: none; color: {T.TEXT_SECONDARY};"
            f" font-size: 12px; padding: 0; text-align: left; }}"
            f"QPushButton:hover {{ color: {T.TEXT_PRIMARY}; }}"
        )
        self._edit_back_button.clicked.connect(self._cancel_overlay_edit)
        edit_header_layout.addWidget(self._edit_back_button)
        edit_header_layout.addStretch()
        self._edit_save_button = QPushButton("Save")
        self._edit_save_button.setFixedHeight(T.CONTROL_HEIGHT_SM)
        icon = self._icon("fa5s.save")
        if icon:
            self._edit_save_button.setIcon(icon)
        self._edit_save_button.setStyleSheet(
            f"QPushButton {{ background-color: {T.ACCENT_MUTED}; border: 1px solid {T.ACCENT};"
            f" color: {T.ACCENT}; border-radius: {T.RADIUS_SM}px; padding: 4px 12px;"
            f" font-weight: 600; }}"
            f"QPushButton:hover {{ background-color: {T.ACCENT}; color: {T.TEXT_ON_ACCENT}; }}"
        )
        self._edit_save_button.clicked.connect(self._save_overlay_edit)
        edit_header_layout.addWidget(self._edit_save_button)
        edit_layout.addWidget(edit_header)

        self._settings_panel = SettingsPanel()
        self._settings_panel.set_toggle_visible(False)
        self._settings_panel.overlay_updated.connect(self._on_overlay_settings_updated)
        edit_layout.addWidget(self._settings_panel, stretch=1)

        self._right_stack.addWidget(self._edit_panel)
        self._right_stack.setCurrentWidget(self._default_panel)

        content_splitter.addWidget(right_widget)
        content_splitter.setSizes([1100, T.PANEL_WIDTH])

        main_layout.addWidget(content_splitter)

        # ---- Status bar -------------------------------------------
        status_bar = QStatusBar()
        self.setStatusBar(status_bar)
        status_bar.setStyleSheet(
            f"QStatusBar {{ background-color: {T.BG_APP}; border-top: 1px solid {T.BORDER_SUBTLE};"
            f" color: {T.TEXT_SECONDARY}; font-size: 11px; }}"
            "QStatusBar::item { border: none; }"
        )
        self._status_label = QLabel("No files loaded")
        self._status_label.setStyleSheet(f"color: {T.TEXT_SECONDARY}; font-size: 11px;")
        status_bar.addWidget(self._status_label)

        self._create_overlay_widgets()

    def _create_overlay_widgets(self):
        for overlay_config in self._default_setup.get("overlays", []):
            self._add_overlay_from_config(overlay_config, self._default_setup.get("assets", {}))
        self._refresh_overlay_list()
        self._video_player.refresh_overlay_visibility()

    def _overlay_default_config(self, overlay_type):
        defaults = self._default_setup.get("overlay_defaults", {})
        return copy.deepcopy(defaults.get(overlay_type, {"type": overlay_type}))

    @staticmethod
    def _deep_merge_config(base, override):
        result = copy.deepcopy(base)
        for key, value in (override or {}).items():
            if isinstance(value, dict) and isinstance(result.get(key), dict):
                result[key] = MainWindow._deep_merge_config(result[key], value)
            else:
                result[key] = copy.deepcopy(value)
        return result

    def _merged_overlay_config(self, overlay_config):
        overlay_type = overlay_config.get("type")
        return self._deep_merge_config(self._overlay_default_config(overlay_type), overlay_config)

    def _add_overlay_from_config(self, overlay_config, assets=None):
        config = self._merged_overlay_config(overlay_config)
        if "_setup_canvas" in overlay_config:
            config["_setup_canvas"] = overlay_config["_setup_canvas"]
        placement = config.get("placement", {})
        channels = config.get("channels", {})
        self._add_overlay_instance(
            config.get("type"),
            title=config.get("title") or "",
            key=config.get("key"),
            default_anchor=placement.get("anchor", "top_left"),
            default_padding=tuple(placement.get("padding", [20, 20])),
            default_relative_to=placement.get("relative_to"),
            default_relative_align=placement.get("relative_align", "left"),
            default_channel_key=channels.get("primary") or channels.get("x"),
            default_channel_y_key=channels.get("y"),
            setup_config=config,
            assets=assets or {},
        )
        self._invalidate_active_overlay_channels()

    def _config_channel_to_model(self, channel_name):
        if not channel_name:
            return None
        if self._telemetry_data is not None and channel_name in self._telemetry_data.channels:
            return channel_name
        if channel_name in CHANNEL_PATTERNS:
            return None
        return channel_name

    def _apply_overlay_config_to_model(self, overlay, config, assets):
        overlay.title = config.get("title") or overlay.title
        overlay.enabled = bool(config.get("enabled", True))

        channels = config.get("channels", {})
        primary = channels.get("primary")
        if overlay.type == "gg":
            overlay.channel = self._config_channel_to_model(channels.get("x"))
            overlay.channel_y = self._config_channel_to_model(channels.get("y"))
            overlay.default_channel_key = channels.get("x")
            overlay.default_channel_y_key = channels.get("y")
        elif overlay.type == "input_hud":
            overlay.input_hud_throttle_channel = channels.get("throttle")
            overlay.input_hud_brake_channel = channels.get("brake")
            overlay.input_hud_steering_channel = channels.get("steering")
            overlay.default_channel_key = channels.get("throttle")
            overlay.default_channel_y_key = channels.get("brake")
        elif overlay.type != "logo":
            overlay.channel = self._config_channel_to_model(primary)
            overlay.default_channel_key = primary

        background = config.get("background", {})
        overlay.background_override = bool(background.get("override", overlay.background_override))
        overlay.background_color = color_from_hex(
            background.get("color"),
            overlay.background_color.name(),
        )
        overlay.background_opacity = float(background.get("opacity", overlay.background_opacity))

        settings = config.get("settings", {})
        if overlay.type == "text":
            overlay.text_format = settings.get("format", overlay.text_format)
            overlay.text_title = settings.get("title", overlay.text_title)
            overlay.text_color = color_from_hex(
                settings.get("text_color"),
                overlay.text_color.name(),
            )
            overlay.text_size = int(settings.get("text_size", overlay.text_size))
            overlay.text_title_size = int(settings.get("title_size", overlay.text_title_size))
            overlay.text_title_size_overridden = bool(
                settings.get("title_size_overridden", overlay.text_title_size_overridden)
            )
            overlay.text_show_graph = bool(settings.get("show_graph", overlay.text_show_graph))
            overlay.text_graph_min = float(settings.get("graph_min", overlay.text_graph_min))
            overlay.text_graph_max = float(settings.get("graph_max", overlay.text_graph_max))
            overlay.text_graph_line_color = color_from_hex(
                settings.get("graph_line_color"),
                overlay.text_graph_line_color.name(),
            )
            overlay.text_graph_show_minor = bool(
                settings.get("graph_show_minor", overlay.text_graph_show_minor)
            )
            overlay.text_graph_minor_interval = float(
                settings.get("graph_minor_interval", overlay.text_graph_minor_interval)
            )
            overlay.text_history_seconds = float(
                settings.get("history_seconds", overlay.text_history_seconds)
            )
        elif overlay.type == "bar":
            overlay.bar_orientation = settings.get("orientation", overlay.bar_orientation)
            overlay.bar_min = float(settings.get("min", overlay.bar_min))
            overlay.bar_max = float(settings.get("max", overlay.bar_max))
            overlay.bar_color = color_from_hex(settings.get("color"), overlay.bar_color.name())
            overlay.bar_label = settings.get("label", overlay.bar_label)
            overlay.bar_show_value = bool(settings.get("show_value", overlay.bar_show_value))
            overlay.bar_value_format = settings.get("value_format", overlay.bar_value_format)
            overlay.bar_width = int(settings.get("width", overlay.bar_width))
            overlay.bar_height = int(settings.get("height", overlay.bar_height))
            overlay.bar_size_overridden = bool(
                settings.get("size_overridden", overlay.bar_size_overridden)
            )
        elif overlay.type == "logo":
            overlay.logo_width = int(settings.get("width", overlay.logo_width))
            overlay.logo_height = int(settings.get("height", overlay.logo_height))
            overlay.logo_asset_id = settings.get("logo_asset_id")
            if overlay.logo_asset_id:
                overlay.logo_path = write_asset(
                    overlay.logo_asset_id,
                    assets.get(overlay.logo_asset_id),
                    self._setup_asset_dir,
                )
        elif overlay.type == "input_hud":
            overlay.input_hud_history_seconds = float(
                settings.get("history_seconds", overlay.input_hud_history_seconds)
            )
            overlay.input_hud_steering_degrees_range = float(
                settings.get(
                    "steering_degrees_range",
                    overlay.input_hud_steering_degrees_range,
                )
            )
        elif overlay.type == "gg":
            overlay.gg_max = float(settings.get("max_g", overlay.gg_max))
            overlay.gg_show_axes = bool(settings.get("show_axes", overlay.gg_show_axes))
            overlay.gg_x_title = settings.get("x_title", overlay.gg_x_title)
            overlay.gg_y_title = settings.get("y_title", overlay.gg_y_title)
            overlay.gg_tail_seconds = float(settings.get("tail_seconds", overlay.gg_tail_seconds))
            overlay.gg_major_tick = float(settings.get("major_tick", overlay.gg_major_tick))
            overlay.gg_minor_tick = float(settings.get("minor_tick", overlay.gg_minor_tick))
            overlay.gg_x_transform = settings.get("x_transform", overlay.gg_x_transform)
            overlay.gg_y_transform = settings.get("y_transform", overlay.gg_y_transform)
        elif overlay.type == "gps":
            overlay.gps_window_before = float(
                settings.get("window_before", overlay.gps_window_before)
            )
            overlay.gps_window_after = float(settings.get("window_after", overlay.gps_window_after))
            overlay.gps_arrow_size = int(settings.get("arrow_size", overlay.gps_arrow_size))
            overlay.gps_speedometer_size = int(
                settings.get("speedometer_size", overlay.gps_speedometer_size)
            )
            overlay.gps_speed_label = settings.get("speed_label", overlay.gps_speed_label)
        elif overlay.type == "gauge":
            overlay.gauge_speed_unit_text = settings.get(
                "speed_unit_text",
                overlay.gauge_speed_unit_text,
            )
            overlay.gauge_rpm_label_text = settings.get(
                "rpm_label_text",
                overlay.gauge_rpm_label_text,
            )
            overlay.gauge_min_rpm = int(settings.get("min_rpm", overlay.gauge_min_rpm))
            overlay.gauge_max_rpm = int(settings.get("max_rpm", overlay.gauge_max_rpm))
            overlay.gauge_minor_tick_rpm = int(
                settings.get("minor_tick_rpm", overlay.gauge_minor_tick_rpm)
            )
            overlay.gauge_major_tick_rpm = int(
                settings.get("major_tick_rpm", overlay.gauge_major_tick_rpm)
            )
            overlay.gauge_label_divisor = int(
                settings.get("label_divisor", overlay.gauge_label_divisor)
            )
            overlay.gauge_shift_lights_enabled = bool(
                settings.get("shift_lights_enabled", overlay.gauge_shift_lights_enabled)
            )
            overlay.gauge_shift_start_rpm = int(
                settings.get("shift_start_rpm", overlay.gauge_shift_start_rpm)
            )
            overlay.gauge_shift_end_rpm = int(
                settings.get("shift_end_rpm", overlay.gauge_shift_end_rpm)
            )
            overlay.gauge_shift_yellow_color = color_from_hex(
                settings.get("shift_yellow_color"),
                overlay.gauge_shift_yellow_color.name(),
            )
            overlay.gauge_shift_orange_color = color_from_hex(
                settings.get("shift_orange_color"),
                overlay.gauge_shift_orange_color.name(),
            )
            overlay.gauge_shift_red_color = color_from_hex(
                settings.get("shift_red_color"),
                overlay.gauge_shift_red_color.name(),
            )

    def _add_overlay_instance(
        self,
        overlay_type,
        title,
        key=None,
        default_anchor="top_left",
        default_padding=(20, 20),
        default_relative_to=None,
        default_relative_align="left",
        default_channel_key=None,
        default_channel_y_key=None,
        bar_color=None,
        setup_config=None,
        assets=None,
    ):
        if overlay_type == "ferrari":
            overlay_type = "gauge"
            title = "Gauge Overlay" if title == "Ferrari Gauge" else title
            key = "gauge" if key == "ferrari" else key
        if default_relative_to == "rpm":
            default_relative_to = "gauge"

        if key is None:
            key = self._next_overlay_key(overlay_type)
        else:
            self._register_overlay_key_counter(overlay_type, key)

        if overlay_type == "gauge":
            widget = GaugeOverlay()
        elif overlay_type == "gg":
            widget = GGDiagram()
        elif overlay_type == "gps":
            widget = GPSTrack()
        elif overlay_type == "bar":
            widget = BarOverlay()
        elif overlay_type == "input_hud":
            widget = InputHud()
        elif overlay_type == "text":
            widget = TextOverlay()
        elif overlay_type == "logo":
            widget = LogoOverlay()
        else:
            return

        overlay = OverlayInstance(key, overlay_type, title, widget)
        overlay.default_anchor = default_anchor
        overlay.default_padding = default_padding
        overlay.default_relative_to = default_relative_to
        overlay.default_relative_align = default_relative_align
        overlay.default_channel_key = default_channel_key
        overlay.default_channel_y_key = default_channel_y_key
        if setup_config:
            self._apply_overlay_config_to_model(overlay, setup_config, assets or {})

        if overlay_type == "bar":
            if setup_config is None:
                overlay.bar_label = title
            if bar_color is not None:
                overlay.bar_color = bar_color
            widget.set_label(overlay.bar_label)
            widget.set_color(overlay.bar_color)
            widget.set_orientation(overlay.bar_orientation)
            widget.set_range(overlay.bar_min, overlay.bar_max)
            widget.set_value_format(overlay.bar_value_format)
            widget.set_show_value(overlay.bar_show_value)
            if getattr(overlay, "bar_size_overridden", False):
                if hasattr(widget, "set_size"):
                    widget.set_size(overlay.bar_width, overlay.bar_height)
            else:
                size = widget.size() if widget.size().isValid() else widget.sizeHint()
                overlay.bar_width = size.width()
                overlay.bar_height = size.height()

        if overlay_type == "input_hud":
            if setup_config is None:
                overlay.input_hud_throttle_channel = default_channel_key
                overlay.input_hud_brake_channel = default_channel_y_key
                overlay.input_hud_steering_channel = "Steering"
                overlay.background_override = True
                overlay.background_color = QColor(T.INSTRUMENT_INPUT_BG)
                overlay.background_opacity = 0.78
            widget.set_history_seconds(overlay.input_hud_history_seconds)
            widget.set_steering_degrees_range(overlay.input_hud_steering_degrees_range)

        if overlay_type == "text":
            if setup_config is None:
                overlay.background_override = True
                overlay.background_color = QColor(T.INSTRUMENT_TEXT_BG)
                overlay.background_opacity = 1.0
            widget.set_title(overlay.text_title)
            widget.set_channel_name(overlay.channel or "")
            widget.set_format(overlay.text_format)
            widget.set_text_color(overlay.text_color)
            widget.set_font_size(overlay.text_size)
            widget.set_title_font_size(overlay.text_title_size)
            widget.set_show_graph(overlay.text_show_graph)
            widget.set_graph_range(overlay.text_graph_min, overlay.text_graph_max)
            widget.set_graph_line_color(overlay.text_graph_line_color)
            widget.set_minor_lines(
                overlay.text_graph_show_minor,
                overlay.text_graph_minor_interval,
            )
            widget.set_history_seconds(overlay.text_history_seconds)

        if overlay_type == "logo":
            widget.set_logo_size(overlay.logo_width, overlay.logo_height)
            widget.set_logo_path(overlay.logo_path)

        if overlay_type == "gg":
            if setup_config is None:
                overlay.background_override = True
                overlay.background_color = QColor(T.BG_PANEL)
                overlay.background_opacity = 0.9
            widget.set_max_g(overlay.gg_max)
            widget.set_axis_visibility(overlay.gg_show_axes)
            widget.set_axis_titles(overlay.gg_x_title, overlay.gg_y_title)
            widget.set_tail_seconds(overlay.gg_tail_seconds)
            widget.set_radial_ticks(overlay.gg_major_tick, overlay.gg_minor_tick)

        if overlay_type == "gps":
            if setup_config is None:
                overlay.background_override = True
                overlay.background_color = QColor(T.INSTRUMENT_DIAL_BASE)
                overlay.background_opacity = 0.9
            widget.set_time_window_bounds(overlay.gps_window_before, overlay.gps_window_after)
            widget.set_arrow_size(overlay.gps_arrow_size)
            widget.set_speedometer_size(overlay.gps_speedometer_size)
            widget.set_speed_label(overlay.gps_speed_label)

        if overlay_type == "gauge":
            widget.set_speed_unit_text(overlay.gauge_speed_unit_text)
            widget.set_rpm_label_text(overlay.gauge_rpm_label_text)
            widget.set_rpm_range(overlay.gauge_min_rpm, overlay.gauge_max_rpm)
            widget.set_tick_steps(overlay.gauge_minor_tick_rpm, overlay.gauge_major_tick_rpm)
            widget.set_label_divisor(overlay.gauge_label_divisor)
            widget.set_shift_lights_enabled(overlay.gauge_shift_lights_enabled)
            widget.set_shift_range(overlay.gauge_shift_start_rpm, overlay.gauge_shift_end_rpm)
            widget.set_shift_colors(
                yellow=overlay.gauge_shift_yellow_color,
                orange=overlay.gauge_shift_orange_color,
                red=overlay.gauge_shift_red_color,
            )

        if overlay.background_override:
            overlay.apply_background(overlay.background_color, overlay.background_opacity)
        else:
            overlay.apply_background(self._global_overlay_bg_color, self._global_overlay_bg_opacity)

        widget.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        widget.setVisible(overlay.enabled)
        self._overlays[key] = overlay
        self._overlay_order.append(key)

        default = {
            "anchor": default_anchor,
            "padding": default_padding,
            "relative_to": default_relative_to,
            "relative_align": default_relative_align,
        }
        self._video_player.add_overlay(widget, key, default=default)
        self._apply_overlay_proxy_config(key, setup_config)

    def _next_overlay_key(self, overlay_type):
        count = self._overlay_type_counters.get(overlay_type, 0) + 1
        self._overlay_type_counters[overlay_type] = count
        return f"{overlay_type}_{count}"

    def _register_overlay_key_counter(self, overlay_type, key):
        prefix = f"{overlay_type}_"
        if not key.startswith(prefix):
            return
        suffix = key[len(prefix) :]
        if not suffix.isdigit():
            return
        self._overlay_type_counters[overlay_type] = max(
            self._overlay_type_counters.get(overlay_type, 0),
            int(suffix),
        )

    def _apply_overlay_proxy_config(self, key, setup_config):
        if not setup_config:
            return
        proxy = self._video_player.get_overlay_proxy(key)
        if proxy is None:
            return
        proxy.setOpacity(float(setup_config.get("opacity", 1.0)))
        geometry = self._geometry_from_setup(key, setup_config)
        if geometry is not None:
            self._video_player.set_overlay_geometry(
                key,
                geometry,
                clamp=self._video_player.has_source_video_size(),
            )

    def _geometry_from_setup(self, key, setup_config):
        geometry = setup_config.get("geometry")
        if isinstance(geometry, dict):
            canvas = setup_config.get("_setup_canvas") or {}
            source_size = self._video_player.get_source_video_size()
            canvas_width = float(canvas.get("width") or source_size.width() or 1.0)
            canvas_height = float(canvas.get("height") or source_size.height() or 1.0)
            if self._video_player.has_source_video_size():
                scale_x = source_size.width() / max(1.0, canvas_width)
                scale_y = source_size.height() / max(1.0, canvas_height)
            else:
                scale_x = 1.0
                scale_y = 1.0
            return {
                "x": float(geometry.get("x", 0.0)) * scale_x,
                "y": float(geometry.get("y", 0.0)) * scale_y,
                "width": float(geometry.get("width", 1.0)) * scale_x,
                "height": float(geometry.get("height", 1.0)) * scale_y,
            }

        position = setup_config.get("position")
        if not (
            isinstance(position, dict)
            and position.get("x") is not None
            and position.get("y") is not None
        ):
            return None

        current = self._video_player.get_overlay_geometry(key)
        if current is None:
            current = {"width": 1.0, "height": 1.0}
        scale = float(setup_config.get("scale", 1.0))
        current["x"] = float(position["x"])
        current["y"] = float(position["y"])
        current["width"] = max(1.0, current["width"] * scale)
        current["height"] = max(1.0, current["height"] * scale)
        return current

    def _apply_global_background(self):
        for overlay in self._overlays.values():
            if not overlay.background_override:
                overlay.apply_background(
                    self._global_overlay_bg_color, self._global_overlay_bg_opacity
                )

    def _get_global_background(self):
        return self._global_overlay_bg_color, self._global_overlay_bg_opacity

    def _set_global_background(self, color, opacity):
        self._global_overlay_bg_color = color
        self._global_overlay_bg_opacity = opacity

    def _refresh_overlay_list(self):
        self._overlay_checkboxes = {}
        self._overlay_edit_buttons = {}
        for i in reversed(range(self._overlay_list_layout.count())):
            item = self._overlay_list_layout.itemAt(i)
            if item is None:
                continue
            widget = item.widget()
            if widget:
                self._overlay_list_layout.removeWidget(widget)
                widget.deleteLater()
            else:
                self._overlay_list_layout.removeItem(item)

        for key in self._overlay_order:
            overlay = self._overlays[key]

            row_widget = QWidget()
            row_widget.setStyleSheet(
                f"QWidget {{ background-color: {T.BG_HOVER};"
                f" border-radius: {T.RADIUS_SM}px; border: 1px solid {T.BORDER_SUBTLE}; }}"
                f"QWidget:hover {{ border-color: {T.BORDER_DEFAULT}; }}"
            )
            row = QHBoxLayout(row_widget)
            row.setContentsMargins(8, 4, 6, 4)
            row.setSpacing(6)

            cb = QCheckBox(overlay.title)
            cb.setChecked(overlay.enabled)
            cb.setStyleSheet(
                f"QCheckBox {{ background: transparent; border: none; color: {T.TEXT_PRIMARY};"
                f" font-size: 12px; }}"
                f"QCheckBox::indicator {{ background-color: {T.BG_INPUT};"
                f" border: 1px solid {T.BORDER_DEFAULT}; border-radius: {T.RADIUS_SM}px; }}"
                f"QCheckBox::indicator:checked {{ background-color: {T.ACCENT};"
                f" border-color: {T.ACCENT}; image: url({T.CHECKMARK_ICON}); }}"
            )
            cb.stateChanged.connect(lambda state, k=key: self._on_overlay_toggled(k, state))

            edit_button = QPushButton("Edit")
            edit_button.setFixedSize(44, 22)
            icon = self._icon("fa5s.edit")
            if icon:
                edit_button.setIcon(icon)
            edit_button.setStyleSheet(
                f"QPushButton {{ background: transparent; border: 1px solid {T.BORDER_DEFAULT};"
                f" color: {T.TEXT_SECONDARY}; border-radius: {T.RADIUS_SM}px;"
                f" font-size: 10px; padding: 0; }}"
                f"QPushButton:hover {{ border-color: {T.ACCENT}; color: {T.ACCENT}; }}"
                f"QPushButton:disabled {{ color: {T.TEXT_DISABLED};"
                f" border-color: {T.BORDER_SUBTLE}; }}"
            )
            edit_button.clicked.connect(lambda _checked, k=key: self._start_overlay_edit(k))
            edit_button.setEnabled(True)
            validation_error = getattr(overlay, "validation_error", "")
            if validation_error:
                row_widget.setToolTip(validation_error)
                cb.setToolTip(validation_error)
                edit_button.setToolTip(validation_error)

            self._overlay_checkboxes[key] = cb
            self._overlay_edit_buttons[key] = edit_button
            row.addWidget(cb, stretch=1)
            row.addWidget(edit_button)
            self._overlay_list_layout.addWidget(row_widget)

    def _add_overlay_from_selector(self):
        overlay_type = self._overlay_type_combo.currentData()
        if not overlay_type:
            return

        overlay_config = self._overlay_default_config(overlay_type)
        if overlay_type == "bar":
            relative_to = "gauge"
            for key in reversed(self._overlay_order):
                if self._overlays[key].type == "bar":
                    relative_to = key
                    break
            overlay_config.setdefault("placement", {})["relative_to"] = relative_to

        self._add_overlay_from_config(overlay_config, self._default_setup.get("assets", {}))
        if overlay_type == "gps":
            if self._telemetry_data is not None:
                self._setup_gps_track()

        self._refresh_overlay_list()

    def _on_position_changed(self, time):
        telemetry_time = time + self._sync_offset
        self._update_overlays_at_time(telemetry_time)
        self._multi_plot.set_current_time(telemetry_time)

    def _on_video_duration_changed(self, duration):
        if duration <= 0:
            return
        if self._selection_end <= 0 or self._selection_end <= self._selection_start:
            self._set_selection(0.0, duration, source="video")

    def _reset_selection_state(self, reseed_from_video=False):
        self._selection_start = 0.0
        self._selection_end = 0.0
        self._video_player.set_selection(0.0, 0.0)

        if reseed_from_video:
            duration = self._video_player.duration
            if duration > 0:
                self._set_selection(0.0, duration, source="reload")

    def _reset_sync_and_selection(self, reseed_from_video=False):
        self._sync_offset = 0.0
        self._reset_selection_state(reseed_from_video=reseed_from_video)
        self._update_sync_label()

    def _on_video_selection_changed(self, start, end):
        self._set_selection(start, end, source="video")

    def _on_overlay_position_changed(self, key, _pos):
        if self._edit_overlay_key == key:
            self._settings_panel.refresh_position()

    def save_overlay_setup(self):
        path, _selected_filter = QFileDialog.getSaveFileName(
            self,
            "Save Overlay Setup",
            "",
            "Overlay Setup (*.json);;JSON Files (*.json);;All Files (*)",
        )
        if not path:
            return
        if not path.lower().endswith(".json"):
            path += ".json"
        try:
            data = setup_from_state(
                self._overlays,
                self._overlay_order,
                self._video_player,
                self._telemetry_data,
                global_background=self._get_global_background(),
            )
            save_setup(path, data)
        except OverlaySetupError as exc:
            QMessageBox.warning(self, "Overlay Setup", str(exc))
            return
        self.statusBar().showMessage(f"Saved overlay setup: {path}", 4000)

    def load_overlay_setup(self):
        if self._telemetry_data is None:
            QMessageBox.warning(
                self,
                "Overlay Setup",
                "Parse telemetry data before loading an overlay setup.",
            )
            return
        path, _selected_filter = QFileDialog.getOpenFileName(
            self,
            "Load Overlay Setup",
            "",
            "Overlay Setup (*.json);;JSON Files (*.json);;All Files (*)",
        )
        if not path:
            return
        try:
            data = load_setup(path)
            warnings = self._replace_overlay_setup(data)
        except OverlaySetupError as exc:
            QMessageBox.warning(self, "Overlay Setup", str(exc))
            return
        self._show_setup_warnings(warnings)
        self.statusBar().showMessage(f"Loaded overlay setup: {path}", 4000)

    def reset_overlay_setup(self):
        warnings = self._replace_overlay_setup(
            self._default_setup,
            require_telemetry=False,
        )
        self._show_setup_warnings(warnings)
        self.statusBar().showMessage("Reset overlay setup to defaults.", 4000)

    def _show_setup_warnings(self, warnings):
        if not warnings:
            return
        QMessageBox.warning(
            self,
            "Overlay Setup",
            "The setup loaded, but some items need manual fixes:\n\n" + "\n".join(warnings),
        )

    def _replace_overlay_setup(self, data, require_telemetry=True):
        if require_telemetry and self._telemetry_data is None:
            raise OverlaySetupError("Parse telemetry data before loading an overlay setup.")

        warnings = []
        invalid_math = set()
        global_background = data.get("global_background", {})
        self._set_global_background(
            color_from_hex(global_background.get("color"), "#ebebeb"),
            float(global_background.get("opacity", 0.35)),
        )
        if self._telemetry_data is not None:
            invalid_math, math_warnings = self._replace_math_channels(data.get("math_channels", []))
            warnings.extend(math_warnings)
            self._map_channels()
            self._populate_channel_checkboxes(self._telemetry_data.get_channel_names())
            self._settings_panel.set_channels(self._telemetry_data.get_channel_names())
            self._update_info_panel()

        self._clear_overlay_instances()
        setup_canvas = data.get("canvas", {})
        for overlay_config in data.get("overlays", []):
            overlay_config = copy.deepcopy(overlay_config)
            overlay_config["_setup_canvas"] = setup_canvas
            self._add_overlay_from_config(overlay_config, data.get("assets", {}))

        if self._telemetry_data is not None:
            self._setup_gps_track()
            warnings.extend(self._disable_invalid_overlay_references(invalid_math))
            self._populate_channel_checkboxes(self._telemetry_data.get_channel_names())
            self._settings_panel.set_channels(self._telemetry_data.get_channel_names())
            self._update_info_panel()

        self._refresh_overlay_list()
        self._video_player.refresh_overlay_visibility()
        telemetry_time = self._video_player.current_time + self._sync_offset
        self._update_overlays_at_time(telemetry_time)
        return warnings

    def _clear_overlay_instances(self):
        if self._edit_overlay_key:
            self._exit_overlay_edit(save=False)
        self._video_player.clear_overlays()
        self._overlays.clear()
        self._overlay_order.clear()
        self._overlay_type_counters.clear()
        self._overlay_checkboxes = {}
        self._overlay_edit_buttons = {}
        self._invalidate_active_overlay_channels()

    def _replace_math_channels(self, math_channels):
        self._telemetry_data.clear_derived_channels()
        warnings = []
        invalid_names = set()
        pending = [item for item in math_channels if isinstance(item, dict)]

        while pending:
            next_pending = []
            progressed = False
            for item in pending:
                name = (item.get("name") or "").strip()
                formula = item.get("formula") or ""
                base_channel = item.get("base_channel")
                if not name:
                    warnings.append("Math channel with no name was skipped.")
                    continue
                try:
                    values, frequency, references = evaluate_formula_samples(
                        self._telemetry_data,
                        formula,
                        base_channel,
                    )
                    self._telemetry_data.add_derived_channel(
                        name,
                        values,
                        unit=item.get("unit"),
                        frequency=frequency,
                        overwrite=True,
                        formula=formula,
                        base_channel=base_channel,
                        references=references,
                    )
                    progressed = True
                except (FormulaError, ValueError) as exc:
                    next_pending.append((item, str(exc)))

            if not next_pending:
                break
            if not progressed:
                for item, reason in next_pending:
                    name = item.get("name") or "Unnamed math channel"
                    invalid_names.add(name)
                    warnings.append(f'Math channel "{name}" is invalid: {reason}')
                break
            pending = [item for item, _reason in next_pending]

        self._map_channels()
        return invalid_names, warnings

    def _disable_invalid_overlay_references(self, invalid_math, restore_previously_invalid=False):
        warnings = []
        for overlay in self._overlays.values():
            missing = self._missing_overlay_channels(overlay, invalid_math)
            was_invalid = bool(getattr(overlay, "validation_error", ""))
            if not missing:
                overlay.validation_error = ""
                if restore_previously_invalid and was_invalid:
                    overlay.enabled = True
                    overlay.widget.setVisible(True)
                continue
            overlay.enabled = False
            overlay.widget.setVisible(False)
            overlay.validation_error = "Missing or invalid channels: " + ", ".join(missing)
            warnings.append(f'"{overlay.title}" was disabled: {overlay.validation_error}')
        return warnings

    def _missing_overlay_channels(self, overlay, invalid_math):
        missing = []
        for channel_name in self._overlay_channel_references(overlay):
            if self._channel_reference_valid(channel_name, invalid_math):
                continue
            missing.append(channel_name)
        return missing

    def _overlay_channel_references(self, overlay):
        if overlay.type == "logo":
            return []
        if overlay.type == "gg":
            return [
                overlay.channel or overlay.default_channel_key,
                overlay.channel_y or overlay.default_channel_y_key,
            ]
        if overlay.type == "input_hud":
            return [
                overlay.input_hud_throttle_channel,
                overlay.input_hud_brake_channel,
                overlay.input_hud_steering_channel,
            ]
        return [overlay.channel or overlay.default_channel_key]

    def _channel_reference_valid(self, channel_name, invalid_math):
        if not channel_name:
            return True
        if channel_name in invalid_math:
            return False
        if self._telemetry_data is None:
            return True
        if channel_name in self._telemetry_data.channels:
            return True
        mapped = self._channel_map.get(channel_name)
        return mapped in self._telemetry_data.channels if mapped else False

    def _invalidate_active_overlay_channels(self):
        self._active_overlay_channels = None

    def _active_overlay_channel_names(self):
        if self._active_overlay_channels is not None:
            return self._active_overlay_channels

        channels = set()
        for overlay in self._overlays.values():
            if not overlay.enabled:
                continue
            if overlay.type == "logo":
                continue

            if overlay.type == "gg":
                candidates = (
                    self._resolve_channel_name(overlay.channel, overlay.default_channel_key),
                    self._resolve_channel_name(overlay.channel_y, overlay.default_channel_y_key),
                )
            elif overlay.type == "input_hud":
                candidates = (
                    self._resolve_channel_name(
                        getattr(overlay, "input_hud_throttle_channel", "Throttle"),
                        "Throttle",
                    ),
                    self._resolve_channel_name(
                        getattr(overlay, "input_hud_brake_channel", "Brake"),
                        "Brake",
                    ),
                    self._resolve_channel_name(
                        getattr(overlay, "input_hud_steering_channel", "Steering"),
                        "Steering",
                    ),
                )
            else:
                candidates = (
                    self._resolve_channel_name(overlay.channel, overlay.default_channel_key),
                )

            channels.update(channel for channel in candidates if channel)

        self._active_overlay_channels = frozenset(channels)
        return self._active_overlay_channels

    def _value_for_mapped_channel(self, values, channel_or_key, fallback_key):
        channel = channel_or_key
        if channel not in values:
            channel = self._channel_map.get(channel_or_key)
        if channel is None and fallback_key:
            channel = self._channel_map.get(fallback_key)
        return values.get(channel, 0.0) if channel else 0.0

    def _resolve_channel_name(self, channel_or_key, fallback_key=None):
        if self._telemetry_data is None:
            return None

        candidates = []
        if channel_or_key:
            candidates.append(channel_or_key)
            mapped = self._channel_map.get(channel_or_key)
            if mapped:
                candidates.append(mapped)
        if fallback_key:
            candidates.append(fallback_key)
            mapped = self._channel_map.get(fallback_key)
            if mapped:
                candidates.append(mapped)

        for name in candidates:
            if name in self._telemetry_data.channels:
                return name
        return None

    def _value_for_channel_at_time(self, channel_name, time, default=0.0):
        if self._telemetry_data is None or not channel_name:
            return default

        channel = self._telemetry_data.get_channel(channel_name)
        if channel is None:
            return default
        try:
            value = channel.get_value_at_time(time)
        except (IndexError, ValueError):
            return default
        return default if value is None else value

    def _values_for_channel_at_times(self, channel_name, sample_times, default=0.0):
        if self._telemetry_data is None or not channel_name or not sample_times:
            return [default for _time in sample_times]

        channel = self._telemetry_data.get_channel(channel_name)
        if channel is None:
            return [default for _time in sample_times]

        try:
            time_array = channel.get_time_array()
        except ValueError:
            return [default for _time in sample_times]

        if len(time_array) == 0 or len(channel.data) == 0:
            return [default for _time in sample_times]

        sample_array = np.asarray(sample_times, dtype=float)
        values = np.interp(sample_array, time_array, channel.data)
        return [default if value is None else float(value) for value in values]

    def _history_times_for_channels(self, channel_names, start_time, end_time):
        times = [float(end_time)]
        if self._telemetry_data is None:
            return times

        for channel_name in set(name for name in channel_names if name):
            channel = self._telemetry_data.get_channel(channel_name)
            if channel is None:
                continue
            try:
                time_array = channel.get_time_array()
            except ValueError:
                continue
            start_idx = int(time_array.searchsorted(start_time, side="left"))
            end_idx = int(time_array.searchsorted(end_time, side="right"))
            times.extend(float(timestamp) for timestamp in time_array[start_idx:end_idx])

        return sorted(set(timestamp for timestamp in times if math.isfinite(timestamp)))

    def _update_overlays_at_time(self, time, for_export=False, frame_time=None):
        if self._telemetry_data is None:
            return

        active_channels = self._active_overlay_channel_names()
        with timed(
            "overlays.update",
            overlays=len(self._overlays),
            channels=len(active_channels),
            export=for_export,
        ):
            values = self._telemetry_data.get_values_at_time(time, active_channels)

            for overlay in self._overlays.values():
                if not overlay.enabled:
                    continue

                if overlay.type == "gauge":
                    channel = overlay.channel
                    if channel is None and overlay.default_channel_key:
                        channel = self._channel_map.get(overlay.default_channel_key)
                    value = values.get(channel) if channel else None
                    if value is not None:
                        if for_export:
                            overlay.widget.set_rpm_immediate(value, frame_time=frame_time)
                            overlay.widget.set_speed(value)
                        else:
                            overlay.widget.set_rpm(value)
                            overlay.widget.set_speed(value)

                elif overlay.type == "gg":
                    x_channel = self._resolve_channel_name(
                        overlay.channel,
                        overlay.default_channel_key,
                    )
                    y_channel = self._resolve_channel_name(
                        overlay.channel_y,
                        overlay.default_channel_y_key,
                    )
                    if for_export:
                        start_time = time - overlay.gg_tail_seconds
                        sample_times = self._history_times_for_channels(
                            [x_channel, y_channel],
                            start_time,
                            time,
                        )
                        lon_values = self._values_for_channel_at_times(x_channel, sample_times)
                        lat_values = self._values_for_channel_at_times(y_channel, sample_times)
                        samples = [
                            (
                                sample_time,
                                apply_gg_transform(lat_g, overlay.gg_y_transform) or 0.0,
                                apply_gg_transform(lon_g, overlay.gg_x_transform) or 0.0,
                            )
                            for sample_time, lon_g, lat_g in zip(
                                sample_times,
                                lon_values,
                                lat_values,
                            )
                        ]
                        overlay.widget.set_history_window(time, samples)
                    else:
                        lon_g = values.get(x_channel, 0.0) if x_channel else 0.0
                        lat_g = values.get(y_channel, 0.0) if y_channel else 0.0
                        lon_g = apply_gg_transform(lon_g, overlay.gg_x_transform)
                        lat_g = apply_gg_transform(lat_g, overlay.gg_y_transform)
                        overlay.widget.set_g_values(lat_g or 0.0, lon_g or 0.0, time)

                elif overlay.type == "bar":
                    channel = overlay.channel
                    if channel is None and overlay.default_channel_key:
                        channel = self._channel_map.get(overlay.default_channel_key)
                    value = values.get(channel, 0.0) if channel else 0.0
                    if value is not None and overlay.bar_max > 1.5 and value <= 1.5:
                        value *= 100
                    overlay.widget.set_value(value)

                elif overlay.type == "input_hud":
                    throttle_ref = getattr(overlay, "input_hud_throttle_channel", "Throttle")
                    brake_ref = getattr(overlay, "input_hud_brake_channel", "Brake")
                    steering_ref = getattr(overlay, "input_hud_steering_channel", "Steering")
                    throttle_channel = (
                        None
                        if throttle_ref is None
                        else self._resolve_channel_name(throttle_ref, "Throttle")
                    )
                    brake_channel = (
                        None
                        if brake_ref is None
                        else self._resolve_channel_name(brake_ref, "Brake")
                    )
                    steering_channel = (
                        None
                        if steering_ref is None
                        else self._resolve_channel_name(steering_ref, "Steering")
                    )

                    if for_export:
                        start_time = time - overlay.input_hud_history_seconds
                        sample_times = self._history_times_for_channels(
                            [throttle_channel, brake_channel, steering_channel],
                            start_time,
                            time,
                        )
                        throttle_values = self._values_for_channel_at_times(
                            throttle_channel,
                            sample_times,
                        )
                        brake_values = self._values_for_channel_at_times(
                            brake_channel,
                            sample_times,
                        )
                        steering_values = self._values_for_channel_at_times(
                            steering_channel,
                            sample_times,
                        )
                        samples = [
                            (sample_time, throttle, brake, steering)
                            for sample_time, throttle, brake, steering in zip(
                                sample_times,
                                throttle_values,
                                brake_values,
                                steering_values,
                            )
                        ]
                        overlay.widget.set_history_window(time, samples)
                    else:
                        throttle = values.get(throttle_channel, 0.0) if throttle_channel else 0.0
                        brake = values.get(brake_channel, 0.0) if brake_channel else 0.0
                        steering = values.get(steering_channel, 0.0) if steering_channel else 0.0
                        overlay.widget.set_inputs(throttle, brake, steering, time)

                elif overlay.type == "text":
                    channel = self._resolve_channel_name(
                        overlay.channel,
                        overlay.default_channel_key,
                    )
                    value = values.get(channel) if channel else None
                    if for_export:
                        start_time = time - overlay.text_history_seconds
                        sample_times = self._history_times_for_channels([channel], start_time, time)
                        sample_values = self._values_for_channel_at_times(
                            channel,
                            sample_times,
                            default=None,
                        )
                        samples = list(zip(sample_times, sample_values))
                        overlay.widget.set_history_window(time, value, samples, resize=False)
                    else:
                        overlay.widget.set_value(value, time)

                elif overlay.type == "gps":
                    channel = overlay.channel
                    if channel is None and overlay.default_channel_key:
                        channel = self._channel_map.get(overlay.default_channel_key)
                    value = values.get(channel) if channel else None
                    overlay.widget.set_speed(value)
                    overlay.widget.set_current_time(time)

    def _on_channel_toggled(self, name, state):
        if state == Qt.CheckState.Checked.value:
            self._add_plot_channel(name)
        else:
            self._remove_plot_channel(name)

    def _add_plot_channel(self, name):
        if self._telemetry_data is None:
            return

        channel = self._telemetry_data.get_channel(name)
        if channel is None:
            return

        time_array = channel.get_time_array()
        color = self._color_for_channel(name)

        self._multi_plot.add_channel(name, channel.data, time_array, color)

    def _remove_plot_channel(self, name):
        self._multi_plot.remove_channel(name)

    def _on_overlay_toggled(self, key, state):
        overlay = self._overlays.get(key)
        if overlay is None:
            return
        overlay.enabled = state == Qt.CheckState.Checked.value
        overlay.widget.setVisible(overlay.enabled)
        self._invalidate_active_overlay_channels()
        self._video_player.refresh_overlay_visibility()
        if key in self._overlay_edit_buttons:
            self._overlay_edit_buttons[key].setEnabled(True)
        if not overlay.enabled and self._edit_overlay_key == key:
            self._cancel_overlay_edit()

    def _start_overlay_edit(self, key):
        overlay = self._overlays.get(key)
        if overlay is None:
            return
        self._edit_overlay_key = key
        proxy = self._video_player.get_overlay_proxy(key)
        self._edit_original_pos = (
            self._video_player.get_overlay_geometry(key) if proxy is not None else None
        )
        adapter = OverlayAdapter(
            overlay,
            self._video_player,
            self._get_global_background,
            self._set_global_background,
            self._apply_global_background,
            self._channel_map,
            self._telemetry_data.get_channel if self._telemetry_data else None,
        )
        self._settings_panel.set_overlay(adapter)
        self._video_player.set_overlay_edit_mode(key, True)
        self._right_stack.setCurrentWidget(self._edit_panel)

    def _save_overlay_edit(self):
        self._exit_overlay_edit(save=True)

    def _cancel_overlay_edit(self):
        if self._edit_overlay_key and self._edit_original_pos is not None:
            self._video_player.set_overlay_geometry(self._edit_overlay_key, self._edit_original_pos)
        self._exit_overlay_edit(save=False)

    def _exit_overlay_edit(self, save):
        self._video_player.set_overlay_edit_mode(None, False)
        self._settings_panel.set_overlay(None)
        self._edit_overlay_key = None
        self._edit_original_pos = None
        self._right_stack.setCurrentWidget(self._default_panel)

    def _on_overlay_settings_updated(self):
        if not self._edit_overlay_key:
            return
        overlay = self._overlays.get(self._edit_overlay_key)
        if overlay is None:
            return
        self._invalidate_active_overlay_channels()
        checkbox = self._overlay_checkboxes.get(self._edit_overlay_key)
        button = self._overlay_edit_buttons.get(self._edit_overlay_key)
        if checkbox:
            checkbox.blockSignals(True)
            checkbox.setChecked(overlay.enabled)
            checkbox.blockSignals(False)
        if button:
            button.setEnabled(True)
        self._video_player.relayout_overlays()

    def _on_plot_time_clicked(self, time):
        video_time = time - self._sync_offset
        self._video_player.seek(max(0, video_time))

    def _on_plot_selection_moved(self, start_time, end_time):
        duration = max(0.0, self._selection_end - self._selection_start)
        if duration <= 0:
            return
        self._sync_offset = start_time - self._selection_start
        self._update_status()
        telemetry_time = self._video_player.current_time + self._sync_offset
        self._update_overlays_at_time(telemetry_time)
        self._multi_plot.set_current_time(telemetry_time)

    def _on_sync_spin_changed(self, value):
        self._sync_offset = value
        self._update_plot_selection()
        telemetry_time = self._video_player.current_time + self._sync_offset
        self._update_overlays_at_time(telemetry_time)
        self._multi_plot.set_current_time(telemetry_time)

    def _on_plot_drag_started(self):
        self._resume_after_drag = self._video_player.is_playing
        if self._resume_after_drag:
            self._video_player.pause()

    def _on_plot_drag_finished(self):
        if self._resume_after_drag:
            self._video_player.play()
        self._resume_after_drag = False

    def _reset_telemetry_state(self):
        self._telemetry_data = None
        self._channel_map = {}
        self._all_channel_names = []
        self._multi_plot.clear_all()
        self._populate_channel_checkboxes([])
        self._settings_panel.set_channels([])
        self._math_channel_button.setEnabled(False)
        self._math_channel_button.setToolTip("Parse telemetry data before creating math channels.")
        self._update_info_panel()
        self._update_status()

    def load_ld_file(self, file_path=None):
        if file_path is None:
            file_path, _ = QFileDialog.getOpenFileName(
                self, "Open Telemetry File", "", "LD Files (*.ld);;All Files (*)"
            )
        if file_path:
            self._ld_path = file_path
            self._update_status()

    def load_video_file(self, file_path=None):
        if file_path is None:
            file_path, _ = QFileDialog.getOpenFileName(
                self,
                "Open Video File",
                "",
                "Video Files (*.mp4 *.avi *.mov *.mkv);;All Files (*)",
            )
        if file_path:
            self._video_path = file_path
            self._reset_selection_state()
            self._video_player.load_video(file_path)
            self._update_status()

    def parse_data(self):
        if not self._ld_path:
            return

        from models.telemetry_data import TelemetryData

        telemetry_data = TelemetryData()
        try:
            telemetry_data.load_from_ld(self._ld_path)
        except Exception as exc:
            self._reset_telemetry_state()
            QMessageBox.warning(
                self,
                "Telemetry Parse Failed",
                "Could not parse the selected telemetry file.\n\n"
                f"File: {os.path.basename(self._ld_path)}\n"
                f"Error: {exc}\n\n"
                "Check that the .ld file is complete, uncorrupted, and in a supported "
                "MoTeC LD format, then try parsing again.",
            )
            return

        self._telemetry_data = telemetry_data

        self._multi_plot.clear_all()
        self._reset_sync_and_selection(reseed_from_video=True)
        self._map_channels()
        self._setup_gps_track()
        warnings = self._disable_invalid_overlay_references(
            set(),
            restore_previously_invalid=True,
        )
        self._populate_channel_checkboxes(self._telemetry_data.get_channel_names())
        self._update_info_panel()
        self._settings_panel.set_channels(self._telemetry_data.get_channel_names())
        self._math_channel_button.setEnabled(True)
        self._math_channel_button.setToolTip("Create a derived channel from telemetry math.")
        self._refresh_overlay_list()
        self._video_player.refresh_overlay_visibility()
        self._update_plot_selection()
        self._update_status()
        self._update_overlays_at_time(self._video_player.current_time + self._sync_offset)
        if warnings:
            self.statusBar().showMessage(" ".join(warnings), 6000)

        skipped_channels = self._telemetry_data.skipped_channels
        if skipped_channels:
            preview = "\n".join(f"- {name}: {reason}" for name, reason in skipped_channels[:8])
            extra = ""
            if len(skipped_channels) > 8:
                extra = f"\n- ...and {len(skipped_channels) - 8} more"
            QMessageBox.warning(
                self,
                "Telemetry Channels Skipped",
                "Telemetry loaded, but some channels could not be read and were skipped.\n\n"
                f"{preview}{extra}\n\n"
                "The file may be partially truncated or contain unsupported channel types.",
            )

    def open_derived_channel_dialog(self):
        if self._telemetry_data is None:
            QMessageBox.warning(
                self, "Math Channel", "Parse telemetry data before creating channels."
            )
            return

        dialog = DerivedChannelDialog(self._telemetry_data, self)
        if dialog.exec() != dialog.DialogCode.Accepted:
            return

        result = dialog.result_data
        if not result:
            return

        name = result["name"]
        was_plotted = self._multi_plot.has_channel(name)
        if was_plotted:
            self._remove_plot_channel(name)

        try:
            self._telemetry_data.add_derived_channel(
                name,
                result["data"],
                unit=result["unit"],
                frequency=result["frequency"],
                overwrite=result["overwrite"],
                formula=result["formula"],
                base_channel=result["base_channel"],
                references=result["references"],
            )
        except ValueError as exc:
            QMessageBox.warning(self, "Math Channel", str(exc))
            if was_plotted:
                self._add_plot_channel(name)
            return

        self._map_channels()
        self._populate_channel_checkboxes(self._telemetry_data.get_channel_names())
        self._settings_panel.set_channels(self._telemetry_data.get_channel_names())
        self._update_info_panel()
        if was_plotted:
            self._add_plot_channel(name)
            checkbox = self._channel_checkboxes.get(name)
            if checkbox is not None:
                checkbox.blockSignals(True)
                checkbox.setChecked(True)
                checkbox.blockSignals(False)

        summary = result["summary"]
        action = "Updated" if result["overwrite"] else "Created"
        self.statusBar().showMessage(
            f"{action} {name}: {summary['valid_count']} valid samples", 4000
        )

    def _map_channels(self):
        self._channel_map = {}
        if self._telemetry_data is None:
            self._invalidate_active_overlay_channels()
            return
        available = self._telemetry_data.get_channel_names()
        self._all_channel_names = sorted(available, key=lambda v: v.lower())

        preferred = {
            "RPM": ["engine.speed", "engine speed", "rpm"],
            "Throttle": ["throttle position", "throttle"],
            "Brake": ["brake state", "brake"],
            "LatG": [
                "ecu.acceleration.y",
                "ecu.y.acceleration",
                "acc g lat",
                "lateral g",
                "lat g",
            ],
            "LonG": [
                "ecu.acceleration.x",
                "ecu.x.acceleration",
                "acc g long",
                "longitudinal g",
                "lon g",
            ],
            "GPS_Lat": ["gps latitude", "gps lat", "latitude"],
            "GPS_Lon": ["gps longitude", "gps lon", "longitude"],
            # Avoid bare "speed" — it matches engine.speed before GPS speed.
            "Speed": [
                "gps.speed",
                "gps speed",
                "speed gps",
                "gps_speed",
                "vehicle speed",
            ],
            "Steering": ["steering", "steer", "steer angle"],
        }

        for key, patterns in preferred.items():
            match = self._find_channel_by_patterns(patterns)
            if match:
                self._channel_map[key] = match
        self._invalidate_active_overlay_channels()

    def _find_channel_by_patterns(self, patterns):
        lower_map = {name.lower(): name for name in self._all_channel_names}
        for pattern in patterns:
            if pattern in lower_map:
                return lower_map[pattern]

        for name_lower, original in lower_map.items():
            for pattern in patterns:
                if pattern in name_lower:
                    return original
        return None

    def _setup_gps_track(self):
        if self._telemetry_data is None:
            return
        lat_channel = self._channel_map.get("GPS_Lat")
        lon_channel = self._channel_map.get("GPS_Lon")

        gps_overlays = [overlay for overlay in self._overlays.values() if overlay.type == "gps"]

        if not gps_overlays:
            return

        if lat_channel and lon_channel:
            lat_data = self._telemetry_data.get_channel(lat_channel)
            lon_data = self._telemetry_data.get_channel(lon_channel)

            if lat_data and lon_data:
                time_array = lat_data.get_time_array()
                for overlay in gps_overlays:
                    if overlay.channel is None:
                        overlay.channel = self._channel_map.get("Speed")
                    overlay.widget.set_track_data(lat_data.data, lon_data.data, time_array)
                    overlay.enabled = True
                    overlay.widget.setVisible(True)
                    if overlay.key in self._overlay_checkboxes:
                        self._overlay_checkboxes[overlay.key].setEnabled(True)
                    if overlay.key in self._overlay_edit_buttons:
                        self._overlay_edit_buttons[overlay.key].setEnabled(True)
            else:
                for overlay in gps_overlays:
                    overlay.enabled = False
                    overlay.widget.setVisible(False)
                    if overlay.key in self._overlay_checkboxes:
                        self._overlay_checkboxes[overlay.key].setEnabled(False)
                    if overlay.key in self._overlay_edit_buttons:
                        self._overlay_edit_buttons[overlay.key].setEnabled(True)
        else:
            for overlay in gps_overlays:
                overlay.enabled = False
                overlay.widget.setVisible(False)
                if overlay.key in self._overlay_checkboxes:
                    self._overlay_checkboxes[overlay.key].setEnabled(False)
                if overlay.key in self._overlay_edit_buttons:
                    self._overlay_edit_buttons[overlay.key].setEnabled(True)
        self._invalidate_active_overlay_channels()

    def _populate_channel_checkboxes(self, channel_names):
        self._all_channel_names = sorted(channel_names, key=lambda v: v.lower())
        has_channels = bool(self._all_channel_names)
        self._channels_group.setSizePolicy(
            QSizePolicy.Policy.Preferred,
            QSizePolicy.Policy.Expanding if has_channels else QSizePolicy.Policy.Maximum,
        )
        self._default_layout.setStretch(self._channels_layout_index, 1 if has_channels else 0)
        self._default_layout.setStretch(self._channels_spacer_index, 0 if has_channels else 1)
        self._apply_channel_filter()

    def _apply_channel_filter(self):
        filter_text = self._channel_search.text().strip()
        selected = (
            set(self._multi_plot.get_channel_names()) if hasattr(self, "_multi_plot") else set()
        )

        for i in reversed(range(self._channels_content_layout.count())):
            item = self._channels_content_layout.itemAt(i)
            if item is None:
                continue
            widget = item.widget()
            if widget:
                self._channels_content_layout.removeWidget(widget)
                widget.deleteLater()
            else:
                self._channels_content_layout.removeItem(item)

        self._channel_checkboxes = {}

        channel_names = (
            filter_channel_names(self._all_channel_names, filter_text, limit=120)
            if filter_text
            else self._all_channel_names[:120]
        )
        selected_missing = sorted(selected - set(channel_names), key=lambda value: value.lower())
        channel_names = selected_missing + channel_names
        for name in channel_names:
            cb = QCheckBox(name)
            cb.setChecked(name in selected)
            cb.stateChanged.connect(lambda state, n=name: self._on_channel_toggled(n, state))
            self._channel_checkboxes[name] = cb
            self._channels_content_layout.addWidget(cb)

        self._channels_content_layout.addStretch()

    def _toggle_info(self):
        self._info_expanded = not self._info_expanded
        self._info_toggle_button.setText("Less" if self._info_expanded else "More")
        self._update_info_panel()

    def _color_for_channel(self, name):
        lower_name = name.lower()
        for display_name, patterns in CHANNEL_PATTERNS.items():
            if display_name in CHANNEL_COLORS:
                for pattern in patterns:
                    if pattern in lower_name:
                        return CHANNEL_COLORS[display_name]
        return (255, 255, 255)

    def _update_info_panel(self):
        if self._telemetry_data is None:
            self._info_label.setText("No data loaded")
            return

        import os

        metadata = self._telemetry_data.metadata
        lines = []
        if self._ld_path:
            lines.append(f"LD File: {os.path.basename(self._ld_path)}")
        if self._video_path:
            lines.append(f"Video File: {os.path.basename(self._video_path)}")
        if metadata.get("venue"):
            lines.append(f"Venue: {metadata['venue']}")
        if metadata.get("datetime"):
            lines.append(f"Date: {metadata['datetime']}")
        if metadata.get("short_comment"):
            lines.append(f"Comment: {metadata['short_comment']}")

        if self._info_expanded:
            if metadata.get("driver"):
                lines.append(f"Driver: {metadata['driver']}")
            if metadata.get("vehicle"):
                lines.append(f"Vehicle: {metadata['vehicle']}")
            if metadata.get("event_name"):
                lines.append(f"Event: {metadata['event_name']}")
            if metadata.get("event_session"):
                lines.append(f"Session: {metadata['event_session']}")
            if metadata.get("event_comment"):
                lines.append(f"Event Note: {metadata['event_comment']}")

        lines.append(f"Duration: {self._telemetry_data.duration:.1f}s")
        lines.append(f"Channels: {len(self._telemetry_data.get_channel_names())}")
        derived_count = len(self._telemetry_data.derived_channel_names)
        if derived_count:
            lines.append(f"Math Channels: {derived_count}")

        self._info_label.setText("\n".join(lines))

    def export_video(self):
        if not self._video_path:
            QMessageBox.warning(self, "Export", "Load a video file before exporting.")
            return

        start_time, end_time = self._normalized_export_range(
            self._selection_start,
            self._selection_end,
            self._video_player.duration,
        )
        if (start_time, end_time) != (self._selection_start, self._selection_end):
            self._set_selection(start_time, end_time, source="video")

        dialog = ExportDialog(self)
        dialog.set_info(start_time, end_time)

        default_dir = os.path.dirname(self._video_path)
        base_name = os.path.splitext(os.path.basename(self._video_path))[0]
        default_path = os.path.join(default_dir, f"{base_name}_export.mp4")
        dialog.path_edit.setText(default_path)

        def start_export():
            if self._exporting:
                dialog.set_status("An export is already running.")
                return

            output_path = dialog.path_edit.text().strip()
            if not output_path:
                dialog.set_status("Choose an output path.")
                return
            if not output_path.lower().endswith(".mp4"):
                output_path += ".mp4"
                dialog.path_edit.setText(output_path)

            if os.path.exists(output_path):
                choice = QMessageBox.question(
                    dialog,
                    "Overwrite File",
                    f"The file already exists:\n{output_path}\n\nOverwrite it?",
                    QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                    QMessageBox.StandardButton.No,
                )
                if choice != QMessageBox.StandardButton.Yes:
                    dialog.set_status("Export cancelled: file overwrite declined.")
                    return

            quality = dialog.quality_combo.currentData()
            self._video_player.relayout_overlays()
            overlay_items = build_overlay_snapshot(self._overlays, self._video_player)

            dialog.set_busy(True)
            dialog.set_status("Starting export...")
            dialog.set_progress(0)
            self._video_player.pause()
            self._exporting = True
            self._export_cancelled = False

            thread = QThread(self)
            worker = _ExportWorker(
                self._video_path,
                output_path,
                start_time,
                end_time,
                quality,
            )
            worker.moveToThread(thread)
            bridge = _ExportUiBridge(self, dialog, output_path, overlay_items, self)
            self._export_thread = thread
            self._export_worker = worker
            self._export_bridge = bridge

            thread.started.connect(worker.run)
            worker.status.connect(bridge.set_status)
            worker.progress.connect(bridge.set_progress)
            worker.compose_requested.connect(bridge.compose_frame_request)
            worker.succeeded.connect(bridge.export_succeeded)
            worker.failed.connect(bridge.export_failed)
            worker.cancelled.connect(bridge.export_cancelled)
            worker.finished.connect(thread.quit)
            worker.finished.connect(worker.deleteLater)
            thread.finished.connect(bridge.export_finished)
            thread.finished.connect(thread.deleteLater)
            thread.start()

        def cancel_export():
            if self._exporting:
                self._export_cancelled = True
                if self._export_worker is not None:
                    self._export_worker.cancel()
                dialog.set_cancelling_mode()
                return
            dialog.close()

        dialog.export_requested.connect(start_export)
        dialog.cancel_requested.connect(cancel_export)
        dialog.exec()

    @staticmethod
    def _normalized_export_range(start_time, end_time, video_duration):
        duration = max(0.0, float(video_duration or 0.0))
        start_time = max(0.0, float(start_time or 0.0))
        end_time = max(start_time, float(end_time or 0.0))

        if duration > 0:
            start_time = min(start_time, duration)
            end_time = min(end_time, duration)
            if end_time <= start_time:
                return 0.0, duration

        return start_time, end_time

    def _delete_export_temp_file(self, path):
        try:
            if path and os.path.exists(path):
                os.remove(path)
        except OSError:
            pass

    def _set_selection(self, start_time, end_time, source="video"):
        if self._selection_updating:
            return
        self._selection_updating = True

        input_start = start_time
        input_end = end_time
        duration = self._video_player.duration
        start_time = max(0.0, start_time)
        end_time = max(start_time, end_time)
        if duration > 0:
            end_time = min(end_time, duration)
            start_time = min(start_time, end_time)

        self._selection_start = start_time
        self._selection_end = end_time

        if source != "video":
            self._video_player.set_selection(start_time, end_time)

        update_plot = source != "plot"
        if source == "plot" and (
            abs(input_start - start_time) > 1e-6 or abs(input_end - end_time) > 1e-6
        ):
            update_plot = True
        if update_plot:
            self._update_plot_selection()

        self._selection_updating = False

    def _update_plot_selection(self):
        if self._telemetry_data is None:
            return
        if self._multi_plot.channel_count() == 0:
            return
        duration = max(0.0, self._selection_end - self._selection_start)
        if duration <= 0:
            return
        start_time = self._selection_start + self._sync_offset
        end_time = start_time + duration
        self._multi_plot.set_selection_window(start_time, end_time)

    def _update_status(self):
        import os

        parts = []
        if self._ld_path:
            parts.append(f"LD: {os.path.basename(self._ld_path)}")
        if self._video_path:
            parts.append(f"Video: {os.path.basename(self._video_path)}")
        self._status_label.setText("  ·  ".join(parts) if parts else "No files loaded")
        self._update_sync_label()

    def _update_sync_label(self):
        if hasattr(self, "_sync_spin"):
            self._sync_spin.blockSignals(True)
            self._sync_spin.setValue(self._sync_offset)
            self._sync_spin.blockSignals(False)
