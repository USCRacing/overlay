from PyQt6.QtCore import QObject, pyqtSignal, QTimer


class PlaybackController(QObject):
    time_changed = pyqtSignal(float)
    state_changed = pyqtSignal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self._time_offset = 0.0
        self._is_playing = False
        self._current_time = 0.0
        self._playback_rate = 1.0
        self._update_timer = QTimer(self)
        self._update_timer.timeout.connect(self._on_timer_update)
        self._last_update_time = None
        self._overlay_widgets = []

    @property
    def time_offset(self):
        return self._time_offset

    @property
    def is_playing(self):
        return self._is_playing

    @property
    def current_time(self):
        return self._current_time

    @property
    def playback_rate(self):
        return self._playback_rate

    def set_time_offset(self, offset):
        self._time_offset = offset
        self.time_changed.emit(self._current_time)

    def get_telemetry_time(self, video_time):
        return video_time + self._time_offset

    def get_video_time(self, telemetry_time):
        return telemetry_time - self._time_offset

    def play(self):
        self._is_playing = True
        self._last_update_time = None
        self._update_timer.start(16)
        self.state_changed.emit()

    def pause(self):
        self._is_playing = False
        self._update_timer.stop()
        self.state_changed.emit()

    def stop(self):
        self._is_playing = False
        self._current_time = 0.0
        self._update_timer.stop()
        self.time_changed.emit(self._current_time)
        self.state_changed.emit()

    def seek(self, time):
        self._current_time = max(0.0, time)
        self._last_update_time = None
        self.time_changed.emit(self._current_time)
        self.update_overlays(self._current_time)

    def set_playback_rate(self, rate):
        self._playback_rate = max(0.1, min(10.0, rate))
        self._last_update_time = None

    def sync_at_point(self, video_time, telemetry_time):
        self._time_offset = telemetry_time - video_time
        self.time_changed.emit(self._current_time)

    def _on_timer_update(self):
        import time

        now = time.time()
        if self._last_update_time is not None:
            elapsed = (now - self._last_update_time) * self._playback_rate
            self._current_time += elapsed
            self.time_changed.emit(self._current_time)
            self.update_overlays(self._current_time)
        self._last_update_time = now

    def update_overlays(self, current_time):
        for widget in self._overlay_widgets:
            if hasattr(widget, "update_telemetry"):
                widget.update_telemetry(current_time)

    def register_overlay_widget(self, widget):
        if widget not in self._overlay_widgets:
            self._overlay_widgets.append(widget)

    def unregister_overlay_widget(self, widget):
        if widget in self._overlay_widgets:
            self._overlay_widgets.remove(widget)
