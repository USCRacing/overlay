from PyQt6.QtWidgets import QWidget, QVBoxLayout
from PyQt6.QtCore import Qt
from PyQt6.QtGui import QColor
import pyqtgraph as pg
import numpy as np
import utils.theme as T


class GPSTrack(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self._lat_data = None
        self._lon_data = None
        self._time_data = None
        self._current_time = 0
        self._time_window = 10
        self._ref_lat = None
        self._ref_lon = None
        self._background_color = QColor(235, 235, 235)
        self._background_opacity = 0.35

        self._setup_ui()
        self.setFixedSize(150, 150)

    def _setup_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)

        self._graphics_widget = pg.GraphicsLayoutWidget()
        self._graphics_widget.setAttribute(
            Qt.WidgetAttribute.WA_TranslucentBackground, True
        )
        self._apply_background()
        layout.addWidget(self._graphics_widget)

        self._plot = self._graphics_widget.addPlot()
        self._plot.setAspectLocked(ratio=1)
        self._plot.setMouseEnabled(x=False, y=False)
        self._plot.setMenuEnabled(False)
        self._plot.hideButtons()
        self._plot.hideAxis("left")
        self._plot.hideAxis("bottom")

        # Style axes consistently with the design system
        for axis_name in ("left", "bottom", "right", "top"):
            ax = self._plot.getAxis(axis_name)
            ax.setPen(pg.mkPen(color=T.BORDER_SUBTLE, width=1))
            ax.setTextPen(pg.mkPen(color=T.PLOT_AXIS_TEXT))

        # Track outline — thin white line
        self._track_line = pg.PlotDataItem(
            pen=pg.mkPen(QColor(255, 255, 255, 120), width=1.5)
        )
        self._plot.addItem(self._track_line)

        # Current position — accent dot
        self._current_pos = pg.ScatterPlotItem(
            size=10,
            pen=pg.mkPen(color=T.ACCENT, width=1),
            brush=pg.mkBrush(T.ACCENT),
        )
        self._plot.addItem(self._current_pos)

    def set_track_data(self, lat_array, lon_array, time_array=None):
        self._lat_data = np.array(lat_array)
        self._lon_data = np.array(lon_array)

        if time_array is not None:
            self._time_data = np.array(time_array)
        else:
            self._time_data = np.arange(len(lat_array))

        if len(self._lat_data) > 0:
            self._ref_lat = self._lat_data[0]
            self._ref_lon = self._lon_data[0]

        self._update_display()

    def _background_qcolor(self):
        if self._background_opacity <= 0.01:
            return None
        color = QColor(self._background_color)
        color.setAlpha(int(255 * self._background_opacity))
        return color

    def _apply_background(self):
        bg = self._background_qcolor()
        if bg is None:
            self._graphics_widget.setBackground(None)
            self._graphics_widget.setStyleSheet("background: transparent;")
        else:
            self._graphics_widget.setBackground(bg)
            self._graphics_widget.setStyleSheet("")

    def set_background(self, color, opacity):
        self._background_color = color
        self._background_opacity = max(0.0, min(1.0, opacity))
        self._apply_background()

    def set_current_time(self, time):
        self._current_time = time
        self._update_display()

    def set_time_window(self, seconds):
        self._time_window = seconds
        self._update_display()

    def _update_display(self):
        if self._lat_data is None or len(self._lat_data) == 0:
            return

        if self._time_data is None:
            return

        window_start = self._current_time - self._time_window
        window_end = self._current_time + self._time_window

        mask = (self._time_data >= window_start) & (self._time_data <= window_end)

        visible_lat = self._lat_data[mask]
        visible_lon = self._lon_data[mask]
        visible_time = self._time_data[mask]

        if len(visible_lat) == 0:
            self._track_line.setData(x=[], y=[])
            self._current_pos.setData(x=[], y=[])
            return

        x = visible_lon - self._ref_lon
        y = visible_lat - self._ref_lat

        x = x * 111000 * np.cos(np.radians(self._ref_lat))
        y = y * 111000

        self._track_line.setData(x=x, y=y)

        current_mask = np.abs(visible_time - self._current_time) < 0.1
        current_indices = np.where(current_mask)[0]

        if len(current_indices) > 0:
            idx = current_indices[0]
            self._current_pos.setData(x=[x[idx]], y=[y[idx]])
        elif len(x) > 0:
            time_diffs = np.abs(visible_time - self._current_time)
            closest_idx = np.argmin(time_diffs)
            self._current_pos.setData(x=[x[closest_idx]], y=[y[closest_idx]])

        if len(x) > 0:
            margin = 10
            x_min, x_max = x.min(), x.max()
            y_min, y_max = y.min(), y.max()

            x_range = x_max - x_min
            y_range = y_max - y_min
            max_range = max(x_range, y_range, 20)

            x_center = (x_min + x_max) / 2
            y_center = (y_min + y_max) / 2

            self._plot.setXRange(
                x_center - max_range / 2 - margin, x_center + max_range / 2 + margin
            )
            self._plot.setYRange(
                y_center - max_range / 2 - margin, y_center + max_range / 2 + margin
            )
