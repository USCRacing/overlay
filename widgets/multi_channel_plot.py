from PyQt6.QtWidgets import QWidget, QVBoxLayout, QScrollArea, QFrame
from PyQt6.QtCore import Qt, pyqtSignal
from .channel_plot import ChannelPlot
import numpy as np


class MultiChannelPlot(QWidget):
    time_clicked = pyqtSignal(float)
    selection_window_moved = pyqtSignal(float, float)

    def __init__(self, parent=None):
        super().__init__(parent)
        self._channel_plots = {}
        self._current_time = 0.0
        self._window_start = 0.0
        self._window_end = 10.0
        self._master_plot = None
        self._setup_ui()

    def _setup_ui(self):
        self.main_layout = QVBoxLayout(self)
        self.main_layout.setContentsMargins(0, 0, 0, 0)
        self.main_layout.setSpacing(2)

        self.scroll_area = QScrollArea()
        self.scroll_area.setWidgetResizable(True)
        self.scroll_area.setHorizontalScrollBarPolicy(
            Qt.ScrollBarPolicy.ScrollBarAlwaysOff
        )
        self.scroll_area.setFrameShape(QFrame.Shape.NoFrame)

        self.scroll_content = QWidget()
        self.scroll_layout = QVBoxLayout(self.scroll_content)
        self.scroll_layout.setContentsMargins(0, 0, 0, 0)
        self.scroll_layout.setSpacing(2)
        self.scroll_layout.addStretch()

        self.scroll_area.setWidget(self.scroll_content)
        self.main_layout.addWidget(self.scroll_area)

    def add_channel(self, name, data, time_array, color=(0, 255, 0)):
        if name in self._channel_plots:
            self.remove_channel(name)

        plot = ChannelPlot()
        plot.set_channel_name(name)
        plot.set_color(color)
        plot.set_data(data, time_array)
        plot.time_clicked.connect(self._on_time_clicked)

        if self._master_plot is not None:
            plot.link_x_axis(self._master_plot)
        else:
            self._master_plot = plot
            plot.selection_moved.connect(self._on_selection_moved)

        self._channel_plots[name] = plot
        self.scroll_layout.insertWidget(self.scroll_layout.count() - 1, plot)

        plot.set_selection_enabled(True, interactive=(plot == self._master_plot))
        plot.set_window(self._window_start, self._window_end)
        plot.set_current_time(self._current_time)

        self._update_y_ranges()

    def remove_channel(self, name):
        if name in self._channel_plots:
            plot = self._channel_plots.pop(name)
            plot.time_clicked.disconnect(self._on_time_clicked)
            self.scroll_layout.removeWidget(plot)
            plot.deleteLater()

            if self._master_plot == plot:
                self._master_plot = None
                if self._channel_plots:
                    self._master_plot = next(iter(self._channel_plots.values()))
                    self._master_plot.selection_moved.connect(self._on_selection_moved)
                    for other_plot in self._channel_plots.values():
                        if other_plot != self._master_plot:
                            other_plot.link_x_axis(self._master_plot)
                            other_plot.set_selection_enabled(True, interactive=False)
                    self._master_plot.set_selection_enabled(True, interactive=True)

    def set_current_time(self, time):
        self._current_time = time
        for plot in self._channel_plots.values():
            plot.set_current_time(time)

    def set_window(self, start, end):
        self._window_start = start
        self._window_end = end
        for plot in self._channel_plots.values():
            plot.set_window(start, end)

    def set_selection_window(self, start, end):
        self._window_start = start
        self._window_end = end
        for plot in self._channel_plots.values():
            plot.set_selection_window(start, end, emit=False)

    def get_channel_names(self):
        return list(self._channel_plots.keys())

    def get_channel_plot(self, name):
        return self._channel_plots.get(name)

    def has_channel(self, name):
        return name in self._channel_plots

    def channel_count(self):
        return len(self._channel_plots)

    def clear_all(self):
        for name in list(self._channel_plots.keys()):
            self.remove_channel(name)
        self._current_time = 0.0
        self._window_start = 0.0
        self._window_end = 10.0

    def set_all_colors(self, color_map):
        for name, color in color_map.items():
            if name in self._channel_plots:
                self._channel_plots[name].set_color(color)

    def _update_y_ranges(self):
        for name, plot in self._channel_plots.items():
            data = plot.channel_data()
            time_array = None
            if hasattr(plot, "_time_array"):
                time_array = plot._time_array

            if data is not None and len(data) > 0:
                if time_array is not None:
                    mask = (time_array >= self._window_start) & (
                        time_array <= self._window_end
                    )
                    if np.any(mask):
                        visible_data = data[mask]
                        finite_mask = np.isfinite(visible_data)
                        if np.any(finite_mask):
                            finite_data = visible_data[finite_mask]
                            y_min = float(np.min(finite_data))
                            y_max = float(np.max(finite_data))
                            if not (np.isfinite(y_min) and np.isfinite(y_max)):
                                continue
                            if max(abs(y_min), abs(y_max)) > 1e30:
                                continue
                            margin = (y_max - y_min) * 0.1 if y_max != y_min else 1.0
                            plot.set_y_range(y_min - margin, y_max + margin)

    def _on_time_clicked(self, time):
        self.time_clicked.emit(time)

    def _on_selection_moved(self, start_time, end_time):
        self._window_start = start_time
        self._window_end = end_time
        for plot in self._channel_plots.values():
            if plot != self._master_plot:
                plot.set_selection_window(start_time, end_time, emit=False)
        self.selection_window_moved.emit(start_time, end_time)

    def resizeEvent(self, a0):
        super().resizeEvent(a0)
        for plot in self._channel_plots.values():
            plot.setMinimumHeight(
                max(100, self.height() // max(1, len(self._channel_plots)))
            )
