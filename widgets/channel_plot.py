from PyQt6.QtWidgets import QWidget, QVBoxLayout
from PyQt6.QtCore import Qt, pyqtSignal
import pyqtgraph as pg
import numpy as np


class ChannelPlot(QWidget):
    time_clicked = pyqtSignal(float)

    def __init__(self, parent=None):
        super().__init__(parent)
        self._channel_data = None
        self._time_array = None
        self._channel_name = ""
        self._time_offset = 0.0
        self._window_size = 10.0
        self._color = (0, 255, 0)
        self._setup_ui()

    def _setup_ui(self):
        self.layout = QVBoxLayout(self)
        self.layout.setContentsMargins(0, 0, 0, 0)

        pg.setConfigOption("background", "#1e1e1e")
        pg.setConfigOption("foreground", "w")

        self.plot_widget = pg.PlotWidget()
        self.plot_widget.showGrid(x=True, y=True, alpha=0.3)
        self.plot_widget.setLabel("left", "Value")
        self.plot_widget.setLabel("bottom", "Time", units="s")

        self.data_curve = self.plot_widget.plot(
            [], [], pen=pg.mkPen(color=self._color, width=1)
        )

        self.position_line = pg.InfiniteLine(
            pos=0, angle=90, pen=pg.mkPen(color=(255, 0, 0), width=2)
        )
        self.plot_widget.addItem(self.position_line)

        self.layout.addWidget(self.plot_widget)

        self.plot_widget.scene().sigMouseClicked.connect(self._on_click)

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
        self.plot_widget.setTitle(name)

    def set_color(self, color):
        self._color = color
        self.data_curve.setPen(pg.mkPen(color=color, width=1))

    def set_data(self, data, time_array):
        self._channel_data = np.asarray(data) if data is not None else None
        self._time_array = np.asarray(time_array) if time_array is not None else None

        if self._channel_data is not None and self._time_array is not None:
            finite_mask = np.isfinite(self._channel_data) & np.isfinite(
                self._time_array
            )
            if np.any(finite_mask):
                self._channel_data = self._channel_data[finite_mask]
                self._time_array = self._time_array[finite_mask]
            else:
                self._channel_data = np.array([])
                self._time_array = np.array([])

        if self._channel_data is not None and self._time_array is not None:
            self.data_curve.setData(self._time_array, self._channel_data)
            if len(self._time_array) > 0:
                x_min = float(self._time_array[0])
                x_max = float(self._time_array[-1])
                if x_max > x_min:
                    self.plot_widget.setLimits(xMin=x_min, xMax=x_max)
                time_range = self._time_array[-1] - self._time_array[0]
                self._window_size = min(10.0, time_range)
                self.set_window(
                    self._time_array[0], self._time_array[0] + self._window_size
                )

    def set_current_time(self, time):
        if self._time_array is not None and len(self._time_array) > 0:
            min_time = float(self._time_array[0])
            max_time = float(self._time_array[-1])
            time = max(min_time, min(max_time, time))
        self.position_line.setPos(time)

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

            self.plot_widget.setXRange(new_min, new_max, padding=0)

    def set_window(self, start_time, end_time):
        if self._time_array is not None and len(self._time_array) > 0:
            min_time = float(self._time_array[0])
            max_time = float(self._time_array[-1])
            start_time = max(min_time, start_time)
            end_time = min(max_time, end_time)
            if end_time <= start_time:
                end_time = start_time + 0.001

        self._time_offset = start_time
        self._window_size = end_time - start_time
        self.plot_widget.setXRange(start_time, end_time, padding=0)

        if self._channel_data is not None and len(self._channel_data) > 0:
            mask = (self._time_array >= start_time) & (self._time_array <= end_time)
            if np.any(mask):
                visible_data = self._channel_data[mask]
                finite_mask = np.isfinite(visible_data)
                if np.any(finite_mask):
                    finite_data = visible_data[finite_mask]
                    y_min = np.min(finite_data)
                    y_max = np.max(finite_data)
                    margin = (y_max - y_min) * 0.1 if y_max != y_min else 1.0
                    self.plot_widget.setYRange(
                        y_min - margin, y_max + margin, padding=0
                    )

    def set_y_range(self, y_min, y_max):
        self.plot_widget.setYRange(y_min, y_max, padding=0)

    def link_x_axis(self, other_plot):
        if isinstance(other_plot, ChannelPlot):
            self.plot_widget.setXLink(other_plot.plot_widget)

    def unlink_x_axis(self):
        self.plot_widget.setXLink(None)

    def _on_click(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            pos = event.scenePos()
            if self.plot_widget.sceneBoundingRect().contains(pos):
                mouse_point = self.plot_widget.plotItem.vb.mapSceneToView(pos)
                self.time_clicked.emit(mouse_point.x())

    def clear(self):
        self._channel_data = None
        self._time_array = None
        self.data_curve.setData([], [])
        self.position_line.setPos(0)
