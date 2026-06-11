import logging

import numpy as np
import pyqtgraph as pg
from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtGui import QColor
from PyQt6.QtWidgets import QWidget, QVBoxLayout, QHBoxLayout, QLabel

import utils.theme as T
from utils.perf import timed


DEFAULT_VIEW_SECONDS = 60.0
MIN_SELECTION_WIDTH = 0.001
PLOT_BLOCK_SIZE = 2048
MIN_DISPLAY_BINS = 128
DISPLAY_POINTS_PER_PIXEL = 2
DOWNSAMPLE_THRESHOLD_PER_PIXEL = 4
logger = logging.getLogger(__name__)


def visible_time_indices(time_array, start_time, end_time):
    if time_array is None or len(time_array) == 0:
        return 0, 0
    if not (np.isfinite(start_time) and np.isfinite(end_time)):
        return 0, 0
    if end_time < start_time:
        return 0, 0

    start_idx = int(np.searchsorted(time_array, start_time, side="left"))
    end_idx = int(np.searchsorted(time_array, end_time, side="right"))
    start_idx = max(0, min(start_idx, len(time_array)))
    end_idx = max(start_idx, min(end_idx, len(time_array)))
    return start_idx, end_idx


def visible_finite_min_max(data, time_array, start_time, end_time):
    if data is None or time_array is None or len(data) == 0 or len(time_array) == 0:
        return None

    sample_count = min(len(data), len(time_array))
    start_idx, end_idx = visible_time_indices(time_array[:sample_count], start_time, end_time)
    if end_idx <= start_idx:
        return None

    visible_data = data[start_idx:end_idx]
    finite_data = visible_data[np.isfinite(visible_data)]
    if len(finite_data) == 0:
        return None

    y_min = float(np.min(finite_data))
    y_max = float(np.max(finite_data))
    if not (np.isfinite(y_min) and np.isfinite(y_max)):
        return None
    if max(abs(y_min), abs(y_max)) > 1e30:
        return None
    return y_min, y_max


def _finite_min_max(values):
    if values is None or len(values) == 0:
        return None
    finite_values = values[np.isfinite(values)]
    if len(finite_values) == 0:
        return None
    y_min = float(np.min(finite_values))
    y_max = float(np.max(finite_values))
    if not (np.isfinite(y_min) and np.isfinite(y_max)):
        return None
    if max(abs(y_min), abs(y_max)) > 1e30:
        return None
    return y_min, y_max


def downsample_visible_envelope(data, time_array, start_idx, end_idx, bin_count):
    if data is None or time_array is None:
        return np.array([]), np.array([])
    if end_idx <= start_idx:
        return np.array([]), np.array([])

    sample_count = end_idx - start_idx
    bin_count = max(1, min(int(bin_count), sample_count))
    edges = np.linspace(start_idx, end_idx, bin_count + 1, dtype=int)
    x_values = []
    y_values = []

    for left, right in zip(edges[:-1], edges[1:]):
        if right <= left:
            continue
        segment = data[left:right]
        finite_mask = np.isfinite(segment)
        if not np.any(finite_mask):
            x_mid = float((time_array[left] + time_array[right - 1]) / 2.0)
            x_values.append(x_mid)
            y_values.append(np.nan)
            continue

        finite_indices = np.flatnonzero(finite_mask)
        finite_values = segment[finite_mask]
        min_pos = int(finite_indices[int(np.argmin(finite_values))])
        max_pos = int(finite_indices[int(np.argmax(finite_values))])
        ordered = sorted(
            ((left + min_pos, float(segment[min_pos])), (left + max_pos, float(segment[max_pos]))),
            key=lambda item: item[0],
        )
        for idx, value in ordered:
            x_values.append(float(time_array[idx]))
            y_values.append(value)

    return np.asarray(x_values, dtype=float), np.asarray(y_values, dtype=float)


class VisiblePlotDataCache:
    def __init__(self, block_size=PLOT_BLOCK_SIZE):
        self._data = None
        self._time_array = None
        self._block_size = block_size
        self._block_mins = np.array([])
        self._block_maxs = np.array([])

    def set_data(self, data, time_array):
        self._data = data
        self._time_array = time_array
        self._build_block_ranges()

    def data(self):
        return self._data

    def time_array(self):
        return self._time_array

    def time_bounds(self):
        if self._time_array is None or len(self._time_array) == 0:
            return None
        min_time = float(self._time_array[0])
        max_time = float(self._time_array[-1])
        if not (np.isfinite(min_time) and np.isfinite(max_time)):
            return None
        if max(abs(min_time), abs(max_time)) > 1e30 or max_time <= min_time:
            return None
        return min_time, max_time

    def visible_indices(self, start_time, end_time):
        if self._data is None or self._time_array is None:
            return 0, 0
        sample_count = min(len(self._data), len(self._time_array))
        return visible_time_indices(self._time_array[:sample_count], start_time, end_time)

    def visible_display_data(self, start_time, end_time, pixel_width):
        if self._data is None or self._time_array is None:
            return np.array([]), np.array([])

        start_idx, end_idx = self.visible_indices(start_time, end_time)
        if end_idx <= start_idx:
            return np.array([]), np.array([])

        visible_count = end_idx - start_idx
        pixel_width = max(MIN_DISPLAY_BINS, int(pixel_width or 0))
        full_threshold = max(MIN_DISPLAY_BINS, pixel_width * DOWNSAMPLE_THRESHOLD_PER_PIXEL)
        if visible_count <= full_threshold:
            return self._time_array[start_idx:end_idx], self._data[start_idx:end_idx]

        bin_count = max(MIN_DISPLAY_BINS, pixel_width * DISPLAY_POINTS_PER_PIXEL)
        return downsample_visible_envelope(
            self._data,
            self._time_array,
            start_idx,
            end_idx,
            bin_count,
        )

    def visible_y_bounds(self, start_time, end_time):
        if self._data is None or self._time_array is None:
            return None

        start_idx, end_idx = self.visible_indices(start_time, end_time)
        if end_idx <= start_idx:
            return None

        block_size = self._block_size
        first_full_block = (start_idx + block_size - 1) // block_size
        last_full_block = end_idx // block_size
        mins = []
        maxs = []

        prefix_end = min(end_idx, first_full_block * block_size)
        if start_idx < prefix_end:
            bounds = _finite_min_max(self._data[start_idx:prefix_end])
            if bounds is not None:
                mins.append(bounds[0])
                maxs.append(bounds[1])

        if first_full_block < last_full_block:
            block_mins = self._block_mins[first_full_block:last_full_block]
            block_maxs = self._block_maxs[first_full_block:last_full_block]
            finite_mins = block_mins[np.isfinite(block_mins)]
            finite_maxs = block_maxs[np.isfinite(block_maxs)]
            if len(finite_mins) > 0 and len(finite_maxs) > 0:
                mins.append(float(np.min(finite_mins)))
                maxs.append(float(np.max(finite_maxs)))

        suffix_start = max(start_idx, last_full_block * block_size)
        if suffix_start < end_idx:
            bounds = _finite_min_max(self._data[suffix_start:end_idx])
            if bounds is not None:
                mins.append(bounds[0])
                maxs.append(bounds[1])

        if not mins or not maxs:
            return None
        y_min = min(mins)
        y_max = max(maxs)
        if max(abs(y_min), abs(y_max)) > 1e30:
            return None
        return y_min, y_max

    def _build_block_ranges(self):
        self._block_mins = np.array([])
        self._block_maxs = np.array([])
        if self._data is None or len(self._data) == 0:
            return

        block_mins = []
        block_maxs = []
        for start in range(0, len(self._data), self._block_size):
            bounds = _finite_min_max(self._data[start : start + self._block_size])
            if bounds is None:
                block_mins.append(np.nan)
                block_maxs.append(np.nan)
            else:
                block_mins.append(bounds[0])
                block_maxs.append(bounds[1])
        self._block_mins = np.asarray(block_mins, dtype=float)
        self._block_maxs = np.asarray(block_maxs, dtype=float)


def format_plot_value(value):
    if not np.isfinite(value):
        return ""

    value = float(value)
    abs_value = abs(value)
    if abs_value >= 1000:
        text = f"{value:.2f}"
    elif abs_value >= 10:
        text = f"{value:.1f}"
    elif abs_value >= 1:
        text = f"{value:.2f}"
    elif abs_value >= 0.0001:
        text = f"{value:.4f}"
    else:
        text = f"{value:.8f}"
    if "." in text:
        text = text.rstrip("0").rstrip(".")
    return text if text not in ("", "-0") else "0"


class ChannelPlot(QWidget):
    time_clicked = pyqtSignal(float)
    selection_moved = pyqtSignal(float, float)
    selection_drag_started = pyqtSignal()
    selection_drag_finished = pyqtSignal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self._channel_data = None
        self._time_array = None
        self._channel_name = ""
        self._time_offset = 0.0
        self._window_size = 10.0
        self._color = (255, 107, 53)
        self._selection_region = None
        self._selection_width = None
        self._selection_updating = False
        self._lock_window = False
        self._last_region = None
        self._dragging_region = False
        self._plot_cache = VisiblePlotDataCache()
        self._setup_ui()

    # ------------------------------------------------------------------ Setup
    def _setup_ui(self):
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)

        # Channel name label strip at the top of each plot
        header = QWidget()
        header.setFixedHeight(20)
        header.setStyleSheet(f"background-color: {T.BG_SURFACE}; border: none;")
        header_layout = QHBoxLayout(header)
        header_layout.setContentsMargins(10, 0, 10, 0)
        header_layout.setSpacing(6)

        self._name_label = QLabel("")
        self._name_label.setStyleSheet(
            f"color: {T.TEXT_SECONDARY}; font-size: 10px; font-weight: 600;"
            f" letter-spacing: 0.5px; background: transparent;"
        )
        header_layout.addWidget(self._name_label)

        self._value_label = QLabel("")
        self._value_label.setStyleSheet(
            f"color: {T.TEXT_PRIMARY}; font-size: 10px; font-weight: 700; background: transparent;"
        )
        header_layout.addWidget(self._value_label)
        header_layout.addStretch()

        self._range_label = QLabel("")
        self._range_label.setStyleSheet(
            f"color: {T.TEXT_DISABLED}; font-size: 10px; background: transparent;"
        )
        header_layout.addWidget(self._range_label)

        outer.addWidget(header)

        # Plot widget
        self.plot_widget = pg.PlotWidget()
        self._style_plot_widget()
        outer.addWidget(self.plot_widget)

        # Playhead line — cyan, matches range slider
        self.position_line = pg.InfiniteLine(
            pos=0,
            angle=90,
            pen=pg.mkPen(color=T.DATA_CYAN, width=1, style=Qt.PenStyle.SolidLine),
        )
        self.plot_widget.addItem(self.position_line)

        # Sync selection region
        region_brush = pg.mkBrush(QColor(T.ACCENT).darker(120))
        region_brush.setColor(QColor(255, 107, 53, 35))
        self._selection_region = pg.LinearRegionItem(
            values=[0, 1],
            movable=False,
            brush=region_brush,
            pen=pg.mkPen(color=T.ACCENT, width=1, style=Qt.PenStyle.DashLine),
        )
        for line in self._selection_region.lines:
            line.setMovable(False)
        self._selection_region.setZValue(5)
        self._selection_region.hide()
        self.plot_widget.addItem(self._selection_region)
        self._selection_region.sigRegionChanged.connect(self._on_region_changed)
        self._selection_region.sigRegionChangeFinished.connect(self._on_region_change_finished)

        self.plot_widget.scene().sigMouseClicked.connect(self._on_click)

    def _style_plot_widget(self):
        """Apply the design system to the pyqtgraph plot widget."""
        pw = self.plot_widget
        pi = pw.getPlotItem()

        # Background
        pw.setBackground(T.PLOT_BG)

        # Grid — two-level hierarchy
        pw.showGrid(x=True, y=True, alpha=1.0)
        pi.getAxis("left").setGrid(60)
        pi.getAxis("bottom").setGrid(60)

        # Axis styling
        axis_pen = pg.mkPen(color=T.BORDER_SUBTLE, width=1)
        tick_pen = pg.mkPen(color=T.PLOT_AXIS_TEXT)
        for axis_name in ("left", "bottom", "top", "right"):
            ax = pi.getAxis(axis_name)
            ax.setPen(axis_pen)
            ax.setTextPen(tick_pen)
            ax.setTickFont(T.font_label())

        # Hide right/top axes
        pi.showAxis("right", False)
        pi.showAxis("top", False)

        # Remove built-in title (we use the header strip)
        pi.setTitle("")

        # Axis labels — minimal, just units hint
        pi.getAxis("left").setLabel("", color=T.PLOT_AXIS_TEXT)
        pi.getAxis("bottom").setLabel("", color=T.PLOT_AXIS_TEXT)

        # Disable auto-range (manual management)
        pw.enableAutoRange(False)

        # Disable default mouse zoom/pan so clicks work for seek
        pw.setMouseEnabled(x=False, y=False)
        pw.getPlotItem().setMenuEnabled(False)
        pw.getPlotItem().hideButtons()

        # Auto-downsampling for performance and clean appearance
        self.data_curve = self.plot_widget.plot(
            [],
            [],
            pen=pg.mkPen(color=QColor(*self._color), width=1.5),
        )
        if hasattr(self.data_curve, "setDownsampling"):
            self.data_curve.setDownsampling(auto=True, method="peak")
        if hasattr(self.data_curve, "setClipToView"):
            self.data_curve.setClipToView(True)

    # ------------------------------------------------------------------ Public API
    def channel_data(self):
        return self._channel_data

    def channel_name(self):
        return self._channel_name

    def time_offset(self):
        return self._time_offset

    def window_size(self):
        return self._window_size

    def set_channel_name(self, name):
        self._channel_name = name
        # Display in the header strip (uppercase, compact)
        self._name_label.setText(name.upper())

    def set_color(self, color):
        self._color = color
        if isinstance(color, tuple):
            qc = QColor(*color)
        else:
            qc = QColor(color)
        self.data_curve.setPen(pg.mkPen(color=qc, width=1.5))
        # Also update name label color to match the channel
        self._name_label.setStyleSheet(
            f"color: rgb({qc.red()},{qc.green()},{qc.blue()});"
            f" font-size: 10px; font-weight: 600; letter-spacing: 0.5px;"
            f" background: transparent;"
        )

    def set_data(self, data, time_array):
        channel_data = np.asarray(data) if data is not None else None
        time_values = np.asarray(time_array) if time_array is not None else None

        if channel_data is not None and time_values is not None:
            if channel_data.ndim != 1 or time_values.ndim != 1:
                logger.warning(
                    "Rejected plot data for %s: expected 1D arrays, got data shape %s and "
                    "time shape %s",
                    self._channel_name or "<unnamed>",
                    channel_data.shape,
                    time_values.shape,
                )
                return
            if len(channel_data) != len(time_values):
                logger.warning(
                    "Rejected plot data for %s: data length %s does not match time length %s",
                    self._channel_name or "<unnamed>",
                    len(channel_data),
                    len(time_values),
                )
                return

            finite_time_mask = np.isfinite(time_values)
            if np.any(finite_time_mask):
                channel_data = channel_data[finite_time_mask]
                time_values = time_values[finite_time_mask]
            else:
                channel_data = np.array([])
                time_values = np.array([])

        self._channel_data = channel_data
        self._time_array = time_values
        self._plot_cache.set_data(channel_data, time_values)

        if self._channel_data is not None and self._time_array is not None:
            if len(self._time_array) > 0:
                x_min = float(self._time_array[0])
                x_max = float(self._time_array[-1])
                if not (np.isfinite(x_min) and np.isfinite(x_max) and x_max > x_min):
                    return
                if max(abs(x_min), abs(x_max)) > 1e30:
                    return
                time_range = self._time_array[-1] - self._time_array[0]
                if np.isfinite(time_range) and time_range > 0:
                    self._window_size = min(DEFAULT_VIEW_SECONDS, float(time_range))
                    self.set_window(
                        float(self._time_array[0]),
                        float(self._time_array[0]) + self._window_size,
                    )
                self._update_region_bounds()
        else:
            self.data_curve.setData([], [])

    def set_current_time(self, time):
        if self._time_array is not None and len(self._time_array) > 0:
            min_time = float(self._time_array[0])
            max_time = float(self._time_array[-1])
            time = max(min_time, min(max_time, time))
        self.position_line.setPos(time)

        # Update live value in header
        has_channel_data = (
            self._channel_data is not None
            and self._time_array is not None
            and len(self._time_array) > 0
        )
        if has_channel_data:
            idx = np.searchsorted(self._time_array, time)
            idx = min(max(0, idx), len(self._channel_data) - 1)
            val = self._channel_data[idx]
            if np.isfinite(val):
                self._value_label.setText(format_plot_value(val))
            else:
                self._value_label.setText("")

        if self._lock_window:
            return

        view_range = self.plot_widget.viewRange()
        x_min, x_max = view_range[0]
        margin = (x_max - x_min) * 0.1

        if time < x_min + margin or time > x_max - margin:
            center = time
            half_window = (x_max - x_min) / 2
            new_min = center - half_window
            new_max = center + half_window

            if self._time_array is not None and len(self._time_array) > 0:
                min_time = float(self._time_array[0])
                max_time = float(self._time_array[-1])
                new_min = max(new_min, min_time)
                new_max = min(new_max, max_time)

            self._apply_view_window(new_min, new_max)

    def set_window(self, start_time, end_time, update_x=True):
        self._apply_view_window(start_time, end_time, update_x=update_x)

    def set_selection_enabled(self, enabled, interactive=False):
        if self._selection_region is None:
            return
        self._selection_region.setVisible(enabled)
        self._selection_region.setMovable(enabled and interactive)

    def set_selection_window(self, start_time, end_time, emit=False):
        if self._selection_updating:
            return self._last_region if self._last_region is not None else (start_time, end_time)

        width = self._selection_window_width(start_time, end_time)
        self._selection_width = width
        start_time, end_time = self._clamp_region_to_width(start_time, width)
        self._lock_window = True

        if self._selection_region is not None:
            self._selection_updating = True
            self._selection_region.setRegion((start_time, end_time))
            self._selection_updating = False
            self._last_region = (start_time, end_time)
        if emit:
            self.selection_moved.emit(start_time, end_time)
        return start_time, end_time

    def _apply_view_window(self, start_time, end_time, update_x=True):
        if self._time_array is not None and len(self._time_array) > 0:
            min_time = float(self._time_array[0])
            max_time = float(self._time_array[-1])
            start_time = max(min_time, start_time)
            end_time = min(max_time, end_time)
            if end_time <= start_time:
                end_time = start_time + 0.001

        self._time_offset = start_time
        self._window_size = end_time - start_time
        if np.isfinite(start_time) and np.isfinite(end_time):
            with timed(
                "plot.set_window",
                channel=self._channel_name,
                start=f"{start_time:.3f}",
                end=f"{end_time:.3f}",
            ):
                if update_x:
                    self.plot_widget.setXRange(start_time, end_time, padding=0)
                self._refresh_visible_curve(start_time, end_time)

        y_bounds = self.visible_y_bounds(start_time, end_time)
        if y_bounds is not None:
            y_min, y_max = y_bounds
            margin = (y_max - y_min) * 0.12 if y_max != y_min else 1.0
            self.plot_widget.setYRange(y_min - margin, y_max + margin, padding=0)
            self._range_label.setText(f"{format_plot_value(y_min)} - {format_plot_value(y_max)}")

    def visible_y_bounds(self, start_time, end_time):
        return self._plot_cache.visible_y_bounds(start_time, end_time)

    def set_y_range(self, y_min, y_max):
        self.plot_widget.setYRange(y_min, y_max, padding=0)
        self._range_label.setText(f"{format_plot_value(y_min)} - {format_plot_value(y_max)}")

    def time_bounds(self):
        if self._time_array is None or len(self._time_array) == 0:
            return None
        min_time = float(self._time_array[0])
        max_time = float(self._time_array[-1])
        if not (np.isfinite(min_time) and np.isfinite(max_time)):
            return None
        if max(abs(min_time), abs(max_time)) > 1e30 or max_time <= min_time:
            return None
        return min_time, max_time

    def link_x_axis(self, other_plot):
        if isinstance(other_plot, ChannelPlot):
            self.plot_widget.setXLink(other_plot.plot_widget)

    def unlink_x_axis(self):
        self.plot_widget.setXLink(None)

    def resizeEvent(self, a0):
        super().resizeEvent(a0)
        if self._time_array is None or len(self._time_array) == 0:
            return
        self._refresh_visible_curve(self._time_offset, self._time_offset + self._window_size)

    # ------------------------------------------------------------------ Internal
    def _refresh_visible_curve(self, start_time, end_time):
        viewport = self.plot_widget.getViewBox()
        pixel_width = viewport.width() if viewport is not None else self.plot_widget.width()
        x_values, y_values = self._plot_cache.visible_display_data(
            start_time,
            end_time,
            pixel_width,
        )
        self.data_curve.setData(x_values, y_values)

    def _on_click(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            pos = event.scenePos()
            if self.plot_widget.sceneBoundingRect().contains(pos):
                mouse_point = self.plot_widget.plotItem.vb.mapSceneToView(pos)
                self.time_clicked.emit(mouse_point.x())

    def _update_region_bounds(self):
        if self._selection_region is None:
            return
        if self._time_array is None or len(self._time_array) == 0:
            return
        min_time = float(self._time_array[0])
        max_time = float(self._time_array[-1])
        if not (np.isfinite(min_time) and np.isfinite(max_time)):
            return
        if max(abs(min_time), abs(max_time)) > 1e30:
            return
        self._selection_region.setBounds((min_time, max_time))

    def _clamp_region(self, start_time, end_time):
        width = self._selection_window_width(start_time, end_time)
        return self._clamp_region_to_width(start_time, width)

    def _selection_window_width(self, start_time, end_time):
        width = end_time - start_time
        if not np.isfinite(width) or width <= 0:
            return MIN_SELECTION_WIDTH
        return max(MIN_SELECTION_WIDTH, float(width))

    def _clamp_region_to_width(self, start_time, width):
        if not np.isfinite(start_time):
            start_time = 0.0
        if not np.isfinite(width) or width <= 0:
            width = MIN_SELECTION_WIDTH

        if self._time_array is None or len(self._time_array) == 0:
            return start_time, start_time + width

        min_time = float(self._time_array[0])
        max_time = float(self._time_array[-1])
        if not (np.isfinite(min_time) and np.isfinite(max_time)):
            return start_time, start_time + width

        span = max_time - min_time
        if span <= 0:
            return min_time, max_time

        visible_width = min(width, span)
        max_start = max_time - visible_width
        start_time = max(min_time, min(max_start, start_time))
        return start_time, start_time + visible_width

    def _on_region_changed(self):
        if self._selection_updating:
            return
        if self._selection_region is None:
            return

        region = self._selection_region.getRegion()
        start_time, end_time = region[0], region[1]

        if self._last_region is not None:
            if self._selection_width is not None:
                end_time = start_time + self._selection_width

        start_time, end_time = self._clamp_region(start_time, end_time)

        if not self._dragging_region:
            self._dragging_region = True
            self.selection_drag_started.emit()

        self._selection_updating = True
        self._selection_region.setRegion((start_time, end_time))
        self._selection_updating = False
        self._last_region = (start_time, end_time)
        self.selection_moved.emit(start_time, end_time)

    def _on_region_change_finished(self):
        if self._dragging_region:
            self._dragging_region = False
            self.selection_drag_finished.emit()
