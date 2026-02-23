from PyQt6.QtWidgets import (
    QWidget,
    QVBoxLayout,
    QHBoxLayout,
    QPushButton,
    QSlider,
    QLabel,
    QGraphicsView,
    QGraphicsScene,
    QGraphicsProxyWidget,
    QSizePolicy,
)
from PyQt6.QtCore import Qt, pyqtSignal, QTimer, QSizeF, QUrl, QPointF
from PyQt6.QtGui import QImage, QPainter
from PyQt6.QtMultimedia import QMediaPlayer, QAudioOutput
from PyQt6.QtMultimediaWidgets import QGraphicsVideoItem


OVERLAY_POSITIONS = {
    "rpm": (20, 20),
    "gg": (20, 160),
    "pedal": (20, 360),
    "gps": (20, 600),
}


class VideoPlayer(QWidget):
    position_changed = pyqtSignal(float)
    duration_changed = pyqtSignal(float)
    state_changed = pyqtSignal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self._video_path = None
        self._overlays = {}
        self._overlay_keys = []
        self._setup_ui()
        self._setup_media_player()
        self.setMinimumSize(640, 360)

    def _setup_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(4)

        self._scene = QGraphicsScene(self)
        self._view = QGraphicsView(self._scene)
        self._view.setStyleSheet("background-color: #1a1a1a;")
        self._view.setRenderHint(QPainter.RenderHint.Antialiasing)
        self._view.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self._view.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self._view.setSizePolicy(
            QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding
        )
        layout.addWidget(self._view)

        controls_layout = QHBoxLayout()
        controls_layout.setContentsMargins(8, 4, 8, 4)

        self._play_button = QPushButton()
        self._play_button.setFixedSize(32, 32)
        self._play_button.setText(">")
        self._play_button.clicked.connect(self._on_play_clicked)
        controls_layout.addWidget(self._play_button)

        self._seek_slider = QSlider(Qt.Orientation.Horizontal)
        self._seek_slider.setRange(0, 1000)
        self._seek_slider.setValue(0)
        self._seek_slider.sliderPressed.connect(self._on_slider_pressed)
        self._seek_slider.sliderReleased.connect(self._on_slider_released)
        self._seek_slider.sliderMoved.connect(self._on_slider_moved)
        controls_layout.addWidget(self._seek_slider)

        self._time_label = QLabel("00:00 / 00:00")
        self._time_label.setStyleSheet("color: white;")
        controls_layout.addWidget(self._time_label)

        layout.addLayout(controls_layout)

        self._slider_pressed = False

    def _setup_media_player(self):
        self._player = QMediaPlayer()
        self._audio_output = QAudioOutput()
        self._player.setAudioOutput(self._audio_output)

        self._video_item = QGraphicsVideoItem()
        self._scene.addItem(self._video_item)
        self._player.setVideoOutput(self._video_item)

        self._player.positionChanged.connect(self._on_position_changed)
        self._player.durationChanged.connect(self._on_duration_changed)
        self._player.playbackStateChanged.connect(self._on_state_changed)

        self._update_timer = QTimer(self)
        self._update_timer.setInterval(33)
        self._update_timer.timeout.connect(self._update_overlay_positions)

    def _on_position_changed(self, position):
        if not self._slider_pressed and self.duration > 0:
            self._seek_slider.setValue(int(position / self.duration * 1000))
        self._update_time_label()
        self.position_changed.emit(self.current_time)

    def _on_duration_changed(self, duration):
        self._update_time_label()
        self.duration_changed.emit(self.duration)

    def _on_state_changed(self):
        if self._player.playbackState() == QMediaPlayer.PlaybackState.PlayingState:
            self._play_button.setText("||")
            self._update_timer.start()
        else:
            self._play_button.setText(">")
            self._update_timer.stop()
        self.state_changed.emit()

    def _on_play_clicked(self):
        if self._player.playbackState() == QMediaPlayer.PlaybackState.PlayingState:
            self.pause()
        else:
            self.play()

    def _on_slider_pressed(self):
        self._slider_pressed = True

    def _on_slider_released(self):
        self._slider_pressed = False
        if self.duration > 0:
            new_time = self._seek_slider.value() / 1000 * self.duration
            self.seek(new_time)

    def _on_slider_moved(self, value):
        if self.duration > 0:
            new_time = value / 1000 * self.duration
            self._update_time_label_at(new_time)

    def _update_time_label(self):
        self._update_time_label_at(self.current_time)

    def _update_time_label_at(self, time):
        current_str = self._format_time(time)
        duration_str = self._format_time(self.duration)
        self._time_label.setText(f"{current_str} / {duration_str}")

    def _format_time(self, seconds):
        mins = int(seconds // 60)
        secs = int(seconds % 60)
        return f"{mins:02d}:{secs:02d}"

    def _update_overlay_positions(self):
        view_rect = self._view.rect()
        for key, (widget, proxy) in self._overlays.items():
            pos = OVERLAY_POSITIONS.get(key, (0, 0))
            proxy.setPos(QPointF(pos[0], pos[1]))
            widget.show()

    @property
    def video_path(self):
        return self._video_path

    @property
    def is_playing(self):
        return self._player.playbackState() == QMediaPlayer.PlaybackState.PlayingState

    @property
    def current_time(self):
        return self._player.position() / 1000.0

    @property
    def duration(self):
        return self._player.duration() / 1000.0

    @property
    def playback_rate(self):
        return self._player.playbackRate()

    def load_video(self, path):
        self._video_path = path
        self._player.setSource(QUrl.fromLocalFile(path))
        self._player.stop()

    def play(self):
        self._player.play()

    def pause(self):
        self._player.pause()

    def stop(self):
        self._player.stop()

    def seek(self, time_seconds):
        self._player.setPosition(int(time_seconds * 1000))

    def set_playback_rate(self, rate):
        clamped_rate = max(0.5, min(2.0, rate))
        self._player.setPlaybackRate(clamped_rate)

    def get_frame_at_time(self, time):
        return QImage()

    def add_overlay(self, widget, key=None):
        proxy = QGraphicsProxyWidget()
        proxy.setWidget(widget)
        self._scene.addItem(proxy)

        if key is None:
            key = f"overlay_{len(self._overlays)}"

        self._overlays[key] = (widget, proxy)
        self._overlay_keys.append(key)
        self._update_overlay_positions()

    def remove_overlay(self, widget):
        for key, (w, proxy) in list(self._overlays.items()):
            if w is widget:
                self._scene.removeItem(proxy)
                del self._overlays[key]
                if key in self._overlay_keys:
                    self._overlay_keys.remove(key)
                widget.setParent(None)
                break

    def get_overlay(self, key):
        if key in self._overlays:
            return self._overlays[key][0]
        return None

    def resizeEvent(self, event):
        super().resizeEvent(event)
        if self._video_item:
            view_size = QSizeF(self._view.size())
            self._video_item.setSize(view_size)
        self._update_overlay_positions()
