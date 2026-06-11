import numpy as np
from PyQt6.QtCore import Qt, pyqtSignal, QTimer, QElapsedTimer
from PyQt6.QtWidgets import QWidget, QVBoxLayout, QScrollArea, QFrame

from .channel_plot import ChannelPlot
import utils.theme as T
from utils.perf import timed


DEFAULT_VIEW_SECONDS = 60.0
MIN_VIEW_SECONDS = 1.0
WHEEL_ZOOM_FACTOR = 0.85
NUDGE_RAMP_SECONDS = (
    (3.0, 10.0),
    (2.0, 5.0),
    (1.0, 2.0),
    (0.0, 1.0),
)
FINE_NUDGE_STEP_SECONDS = 0.1


class MultiChannelPlot(QWidget):
    time_clicked = pyqtSignal(float)
    selection_window_moved = pyqtSignal(float, float)
    selection_drag_started = pyqtSignal()
    selection_drag_finished = pyqtSignal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self._channel_plots = {}
        self._current_time = 0.0
        self._window_start = 0.0
        self._window_end = 10.0
        self._view_start = 0.0
        self._view_end = DEFAULT_VIEW_SECONDS
        self._view_initialized = False
        self._data_min = None
        self._data_max = None
        self._master_plot = None
        self._nudge_timer = QTimer(self)
        self._nudge_timer.setInterval(150)
        self._nudge_timer.timeout.connect(self._on_nudge_tick)
        self._nudge_key = None
        self._nudge_shift = False
        self._nudge_elapsed = QElapsedTimer()
        self._zoom_timer = QTimer(self)
        self._zoom_timer.setSingleShot(True)
        self._zoom_timer.setInterval(16)
        self._zoom_timer.timeout.connect(self._apply_pending_zoom)
        self._pending_zoom_delta = 0
        self._pending_zoom_anchor = None
        self._selection_sync_timer = QTimer(self)
        self._selection_sync_timer.setSingleShot(True)
        self._selection_sync_timer.setInterval(16)
        self._selection_sync_timer.timeout.connect(self._flush_follower_selection)
        self._pending_follower_selection = None
        self._setup_ui()

    def _setup_ui(self):
        self.main_layout = QVBoxLayout(self)
        self.main_layout.setContentsMargins(0, 0, 0, 0)
        self.main_layout.setSpacing(0)

        self.scroll_area = QScrollArea()
        self.scroll_area.setWidgetResizable(True)
        self.scroll_area.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.scroll_area.setFrameShape(QFrame.Shape.NoFrame)
        self.scroll_area.setStyleSheet(f"QScrollArea {{ background: {T.PLOT_BG}; border: none; }}")

        self.scroll_content = QWidget()
        self.scroll_content.setStyleSheet(f"background: {T.PLOT_BG};")
        self.scroll_layout = QVBoxLayout(self.scroll_content)
        self.scroll_layout.setContentsMargins(0, 0, 0, 0)
        self.scroll_layout.setSpacing(1)
        self.scroll_layout.addStretch()

        self.scroll_area.setWidget(self.scroll_content)
        self.main_layout.addWidget(self.scroll_area)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.scroll_area.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.scroll_area.setFocusProxy(self)
        self.scroll_area.viewport().installEventFilter(self)

    def add_channel(self, name, data, time_array, color=(0, 255, 0)):
        if name in self._channel_plots:
            self.remove_channel(name)

        plot = ChannelPlot()
        plot.set_channel_name(name)
        plot.set_color(color)
        plot.set_data(data, time_array)
        plot.time_clicked.connect(self._on_time_clicked)
        plot.plot_widget.installEventFilter(self)
        plot.plot_widget.viewport().installEventFilter(self)

        if self._master_plot is not None:
            plot.link_x_axis(self._master_plot)
        else:
            self._master_plot = plot
            plot.selection_moved.connect(self._on_selection_moved)
            plot.selection_drag_started.connect(self.selection_drag_started.emit)
            plot.selection_drag_finished.connect(self._on_master_drag_finished)

        self._channel_plots[name] = plot
        self.scroll_layout.insertWidget(self.scroll_layout.count() - 1, plot)
        self._refresh_time_bounds()
        if not self._view_initialized:
            self._set_default_view_from_bounds()

        plot.set_selection_enabled(True, interactive=(plot == self._master_plot))
        self._apply_view_window()
        if plot == self._master_plot:
            self._window_start, self._window_end = plot.set_selection_window(
                self._window_start,
                self._window_end,
                emit=False,
            )
        else:
            plot.set_selection_window(self._window_start, self._window_end, emit=False)
        plot.set_current_time(self._current_time)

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
                    self._master_plot.selection_drag_started.connect(
                        self.selection_drag_started.emit
                    )
                    self._master_plot.selection_drag_finished.connect(self._on_master_drag_finished)
                    for other_plot in self._channel_plots.values():
                        if other_plot != self._master_plot:
                            other_plot.link_x_axis(self._master_plot)
                            other_plot.set_selection_enabled(True, interactive=False)
                    self._master_plot.set_selection_enabled(True, interactive=True)
            self._refresh_time_bounds()
            self._clamp_view_to_bounds()
            self._apply_view_window()

    def set_current_time(self, time):
        self._current_time = time
        for plot in self._channel_plots.values():
            plot.set_current_time(time)

    def set_window(self, start, end):
        self._view_initialized = True
        self._view_start = start
        self._view_end = end
        self._clamp_view_to_bounds()
        self._apply_view_window()

    def set_view_window(self, start, end):
        self.set_window(start, end)

    def reset_view_window(self):
        self._set_default_view_from_bounds()
        self._apply_view_window()

    def view_window(self):
        return self._view_start, self._view_end

    def selection_window(self):
        return self._window_start, self._window_end

    def set_selection_window(self, start, end, emit=False):
        self._pending_follower_selection = None
        if self._selection_sync_timer.isActive():
            self._selection_sync_timer.stop()
        actual_start = start
        actual_end = end
        if self._master_plot is not None:
            actual_start, actual_end = self._master_plot.set_selection_window(
                start,
                end,
                emit=False,
            )
            for plot in self._channel_plots.values():
                if plot != self._master_plot:
                    plot.set_selection_window(actual_start, actual_end, emit=False)
        else:
            for plot in self._channel_plots.values():
                actual_start, actual_end = plot.set_selection_window(
                    actual_start,
                    actual_end,
                    emit=False,
                )

        self._window_start = actual_start
        self._window_end = actual_end
        if emit:
            self.selection_window_moved.emit(actual_start, actual_end)
        return actual_start, actual_end

    def get_channel_names(self):
        return list(self._channel_plots.keys())

    def get_channel_plot(self, name):
        return self._channel_plots.get(name)

    def has_channel(self, name):
        return name in self._channel_plots

    def channel_count(self):
        return len(self._channel_plots)

    def clear_all(self):
        self._zoom_timer.stop()
        self._selection_sync_timer.stop()
        self._pending_zoom_delta = 0
        self._pending_zoom_anchor = None
        self._pending_follower_selection = None
        for name in list(self._channel_plots.keys()):
            self.remove_channel(name)
        self._current_time = 0.0
        self._window_start = 0.0
        self._window_end = 10.0
        self._view_start = 0.0
        self._view_end = DEFAULT_VIEW_SECONDS
        self._view_initialized = False
        self._data_min = None
        self._data_max = None

    def set_all_colors(self, color_map):
        for name, color in color_map.items():
            if name in self._channel_plots:
                self._channel_plots[name].set_color(color)

    def _on_time_clicked(self, time):
        self.time_clicked.emit(time)

    def _on_selection_moved(self, start_time, end_time):
        self._window_start = start_time
        self._window_end = end_time
        self._schedule_follower_selection(start_time, end_time)
        self.selection_window_moved.emit(start_time, end_time)

    def _on_master_drag_finished(self):
        self._flush_follower_selection()
        self.selection_drag_finished.emit()

    @staticmethod
    def _nudge_step_for_elapsed(elapsed_seconds, shift_mode):
        if shift_mode:
            return FINE_NUDGE_STEP_SECONDS
        for threshold, step in NUDGE_RAMP_SECONDS:
            if elapsed_seconds >= threshold:
                return step
        return 1.0

    def _apply_nudge(self, direction, shift_mode, step=None):
        if self._window_end <= self._window_start:
            return
        if step is None:
            step = self._nudge_step_for_elapsed(0.0, shift_mode)
        delta = step * direction
        start = self._window_start + delta
        end = self._window_end + delta
        self.set_selection_window(start, end, emit=True)

    def _refresh_time_bounds(self):
        bounds = []
        for plot in self._channel_plots.values():
            plot_bounds = plot.time_bounds()
            if plot_bounds is not None:
                bounds.append(plot_bounds)
        if not bounds:
            self._data_min = None
            self._data_max = None
            return
        self._data_min = min(start for start, _ in bounds)
        self._data_max = max(end for _, end in bounds)

    def _set_default_view_from_bounds(self):
        self._refresh_time_bounds()
        if self._data_min is None or self._data_max is None:
            return
        total_span = self._data_max - self._data_min
        if total_span <= 0:
            return
        view_span = min(DEFAULT_VIEW_SECONDS, total_span)
        self._view_start = self._data_min
        self._view_end = self._data_min + view_span
        self._view_initialized = True

    def _clamp_view_to_bounds(self):
        if self._data_min is None or self._data_max is None:
            return
        total_span = self._data_max - self._data_min
        if total_span <= 0:
            return
        span = max(MIN_VIEW_SECONDS, self._view_end - self._view_start)
        span = min(span, total_span)
        start = self._view_start
        end = start + span
        if end > self._data_max:
            end = self._data_max
            start = end - span
        if start < self._data_min:
            start = self._data_min
            end = start + span
        self._view_start = start
        self._view_end = end

    def _apply_view_window(self):
        self._clamp_view_to_bounds()
        with timed(
            "multi_plot.apply_view",
            channels=len(self._channel_plots),
            start=f"{self._view_start:.3f}",
            end=f"{self._view_end:.3f}",
        ):
            for plot in self._channel_plots.values():
                plot.set_window(
                    self._view_start,
                    self._view_end,
                    update_x=(self._master_plot is None or plot == self._master_plot),
                )

    def _zoom_view(self, wheel_steps, anchor_time=None):
        if self._data_min is None or self._data_max is None:
            return
        current_span = self._view_end - self._view_start
        total_span = self._data_max - self._data_min
        if current_span <= 0 or total_span <= 0:
            return

        factor = WHEEL_ZOOM_FACTOR**wheel_steps
        new_span = current_span * factor
        new_span = max(MIN_VIEW_SECONDS, min(total_span, new_span))

        if anchor_time is None or not np.isfinite(anchor_time):
            anchor_time = self._view_start + current_span / 2
        anchor_time = max(self._data_min, min(self._data_max, anchor_time))
        anchor_ratio = (anchor_time - self._view_start) / current_span
        anchor_ratio = max(0.0, min(1.0, anchor_ratio))

        self._view_start = anchor_time - new_span * anchor_ratio
        self._view_end = self._view_start + new_span
        self._apply_view_window()

    def _queue_zoom(self, delta, anchor_time):
        self._pending_zoom_delta += delta
        self._pending_zoom_anchor = anchor_time
        if not self._zoom_timer.isActive():
            self._zoom_timer.start()

    def _apply_pending_zoom(self):
        delta = self._pending_zoom_delta
        anchor = self._pending_zoom_anchor
        self._pending_zoom_delta = 0
        self._pending_zoom_anchor = None
        if delta == 0:
            return
        wheel_steps = delta / 120.0
        if abs(wheel_steps) < 0.1:
            wheel_steps = 1.0 if delta > 0 else -1.0
        wheel_steps = max(-12.0, min(12.0, wheel_steps))
        self._zoom_view(wheel_steps, anchor)

    def _schedule_follower_selection(self, start_time, end_time):
        self._pending_follower_selection = (start_time, end_time)
        if not self._selection_sync_timer.isActive():
            self._selection_sync_timer.start()

    def _flush_follower_selection(self):
        if self._pending_follower_selection is None:
            return
        start_time, end_time = self._pending_follower_selection
        self._pending_follower_selection = None
        for plot in self._channel_plots.values():
            if plot != self._master_plot:
                plot.set_selection_window(start_time, end_time, emit=False)

    def _wheel_anchor_time(self, event, source_widget):
        if not hasattr(event, "position"):
            return None
        global_point = source_widget.mapToGlobal(event.position().toPoint())
        for plot in self._channel_plots.values():
            local = plot.plot_widget.mapFromGlobal(global_point)
            if plot.plot_widget.rect().contains(local):
                scene_pos = plot.plot_widget.mapToScene(local)
                return plot.plot_widget.plotItem.vb.mapSceneToView(scene_pos).x()
        return None

    def _on_nudge_tick(self):
        if self._nudge_key is None:
            return
        elapsed = self._nudge_elapsed.elapsed() / 1000.0
        direction = -1 if self._nudge_key == Qt.Key.Key_Left else 1
        step = self._nudge_step_for_elapsed(elapsed, self._nudge_shift)
        self._apply_nudge(direction, self._nudge_shift, step=step)

    def keyPressEvent(self, a0):
        if a0.key() in (Qt.Key.Key_Left, Qt.Key.Key_Right):
            if self._nudge_key is None:
                self._nudge_key = a0.key()
                self._nudge_shift = bool(a0.modifiers() & Qt.KeyboardModifier.ShiftModifier)
                self._nudge_elapsed.start()
                direction = -1 if self._nudge_key == Qt.Key.Key_Left else 1
                step = self._nudge_step_for_elapsed(0.0, self._nudge_shift)
                self._apply_nudge(direction, self._nudge_shift, step=step)
                self._nudge_timer.start()
                a0.accept()
                return
        super().keyPressEvent(a0)

    def keyReleaseEvent(self, a0):
        if a0.key() == self._nudge_key:
            self._nudge_timer.stop()
            self._nudge_key = None
            self._nudge_shift = False
            a0.accept()
            return
        super().keyReleaseEvent(a0)

    def focusOutEvent(self, a0):
        if self._nudge_timer.isActive():
            self._nudge_timer.stop()
            self._nudge_key = None
            self._nudge_shift = False
        super().focusOutEvent(a0)

    def resizeEvent(self, a0):
        super().resizeEvent(a0)
        n = max(1, len(self._channel_plots))
        # Minimum 90 px per plot; distribute height evenly if more space available
        per_plot = max(90, self.height() // n)
        for plot in self._channel_plots.values():
            plot.setMinimumHeight(per_plot)

    def eventFilter(self, a0, a1):
        if a1.type() == a1.Type.MouseButtonPress:
            self.setFocus(Qt.FocusReason.MouseFocusReason)
        elif a1.type() == a1.Type.Wheel and self._channel_plots:
            self.setFocus(Qt.FocusReason.MouseFocusReason)
            delta = a1.angleDelta().y()
            if delta != 0:
                self._queue_zoom(delta, self._wheel_anchor_time(a1, a0))
                a1.accept()
                return True
        return super().eventFilter(a0, a1)
