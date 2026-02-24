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
    QGraphicsItem,
)
from PyQt6.QtCore import Qt, pyqtSignal, QTimer, QSizeF, QUrl, QPointF
from PyQt6.QtGui import QImage, QPainter
from PyQt6.QtMultimedia import QMediaPlayer, QAudioOutput
from PyQt6.QtMultimediaWidgets import QGraphicsVideoItem


OVERLAY_DEFAULTS = {
    "gg": {"anchor": "top_left", "padding": (20, 20)},
    "gps": {"anchor": "bottom_left", "padding": (20, 20)},
    "rpm": {"anchor": "bottom_right", "padding": (20, 20)},
    "pedal": {"anchor": "bottom_right", "padding": (20, 20), "relative_to": "rpm"},
}


class OverlayProxy(QGraphicsProxyWidget):
    position_changed = pyqtSignal(QPointF)

    def itemChange(self, change, value):
        if change == QGraphicsItem.GraphicsItemChange.ItemPositionHasChanged:
            self.position_changed.emit(value)
        return super().itemChange(change, value)


class VideoPlayer(QWidget):
    position_changed = pyqtSignal(float)
    duration_changed = pyqtSignal(float)
    state_changed = pyqtSignal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self._video_path = None
        self._overlays = {}
        self._overlay_keys = []
        self._overlay_user_positions = {}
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
        self._view.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._view.setDragMode(QGraphicsView.DragMode.NoDrag)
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
        self._seek_slider.setRange(0, 0)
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
        self._video_item.setPos(0, 0)
        self._scene.addItem(self._video_item)
        self._player.setVideoOutput(self._video_item)
        self._video_item.nativeSizeChanged.connect(self._sync_video_layout)

        self._player.positionChanged.connect(self._on_position_changed)
        self._player.durationChanged.connect(self._on_duration_changed)
        self._player.playbackStateChanged.connect(self._on_state_changed)

        self._update_timer = QTimer(self)
        self._update_timer.setInterval(33)
        self._update_timer.timeout.connect(self._update_overlay_positions)

    def _on_position_changed(self, position):
        if not self._slider_pressed:
            self._seek_slider.setValue(int(position))
        self._update_time_label()
        self.position_changed.emit(self.current_time)

    def _on_duration_changed(self, duration):
        self._seek_slider.setRange(0, max(0, int(duration)))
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
        self.seek(self._seek_slider.value() / 1000.0)

    def _on_slider_moved(self, value):
        self._update_time_label_at(value / 1000.0)

    def _update_time_label(self):
        self._update_time_label_at(self.current_time)

    def _sync_video_layout(self):
        if self._video_item is None:
            return
        view_size = QSizeF(self._view.viewport().size())
        if view_size.width() < 1 or view_size.height() < 1:
            return
        self._video_item.setSize(view_size)
        self._video_item.setPos(0, 0)
        bounds = self._video_item.boundingRect()
        self._scene.setSceneRect(bounds)
        self._view.setSceneRect(bounds)
        self._update_overlay_positions()

    def _update_time_label_at(self, time):
        current_str = self._format_time(time)
        duration_str = self._format_time(self.duration)
        self._time_label.setText(f"{current_str} / {duration_str}")

    def _format_time(self, seconds):
        mins = int(seconds // 60)
        secs = int(seconds % 60)
        return f"{mins:02d}:{secs:02d}"

    def _update_overlay_positions(self):
        video_scene_rect = None
        if self._video_item is not None:
            video_scene_rect = self._video_item.sceneBoundingRect()

        if (
            video_scene_rect is None
            or video_scene_rect.width() < 1
            or video_scene_rect.height() < 1
        ):
            view_scene_rect = self._view.mapToScene(
                self._view.viewport().rect()
            ).boundingRect()
            video_scene_rect = view_scene_rect

        video_top_left = video_scene_rect.topLeft()
        video_width = video_scene_rect.width()
        video_height = video_scene_rect.height()

        default_positions = {}

        for key, (widget, proxy) in self._overlays.items():
            proxy.setVisible(widget.isVisible())

            if key in self._overlay_user_positions:
                proxy.setPos(self._overlay_user_positions[key])
                continue

            widget.adjustSize()
            size = widget.size() if widget.size().isValid() else widget.sizeHint()
            width = size.width()
            height = size.height()

            defaults = OVERLAY_DEFAULTS.get(
                key, {"anchor": "top_left", "padding": (20, 20)}
            )
            padding_x, padding_y = defaults.get("padding", (20, 20))

            if defaults.get("relative_to") == "rpm" and "rpm" in self._overlays:
                rpm_widget, rpm_proxy = self._overlays["rpm"]
                rpm_size = (
                    rpm_widget.size()
                    if rpm_widget.size().isValid()
                    else rpm_widget.sizeHint()
                )
                rpm_width = rpm_size.width()
                rpm_height = rpm_size.height()
                rpm_pos = default_positions.get("rpm")
                if rpm_pos is None:
                    rpm_pos = QPointF(
                        video_top_left.x() + video_width - rpm_width - padding_x,
                        video_top_left.y() + video_height - rpm_height - padding_y,
                    )
                    default_positions["rpm"] = rpm_pos
                x = rpm_pos.x() - width - padding_x
                y = rpm_pos.y() + rpm_height - height
                pos = QPointF(max(0, x), max(0, y))
            else:
                anchor = defaults.get("anchor", "top_left")
                if anchor == "bottom_left":
                    pos = QPointF(
                        video_top_left.x() + padding_x,
                        video_top_left.y() + video_height - height - padding_y,
                    )
                elif anchor == "bottom_right":
                    pos = QPointF(
                        video_top_left.x() + video_width - width - padding_x,
                        video_top_left.y() + video_height - height - padding_y,
                    )
                else:
                    pos = QPointF(
                        video_top_left.x() + padding_x,
                        video_top_left.y() + padding_y,
                    )

            min_x = video_top_left.x()
            min_y = video_top_left.y()
            max_x = video_top_left.x() + max(0, video_width - width)
            max_y = video_top_left.y() + max(0, video_height - height)
            clamped_pos = QPointF(
                min(max(pos.x(), min_x), max_x),
                min(max(pos.y(), min_y), max_y),
            )

            default_positions[key] = clamped_pos
            proxy.setPos(clamped_pos)

    def refresh_overlay_visibility(self):
        for widget, proxy in self._overlays.values():
            proxy.setVisible(widget.isVisible())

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
        self._sync_video_layout()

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
        proxy = OverlayProxy()
        proxy.setWidget(widget)
        proxy.setFlag(QGraphicsItem.GraphicsItemFlag.ItemIsMovable, True)
        proxy.setFlag(QGraphicsItem.GraphicsItemFlag.ItemIsSelectable, True)
        self._scene.addItem(proxy)

        if key is None:
            key = f"overlay_{len(self._overlays)}"

        self._overlays[key] = (widget, proxy)
        self._overlay_keys.append(key)
        proxy.position_changed.connect(
            lambda pos, k=key: self._on_overlay_moved(k, pos)
        )
        widget.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        self._update_overlay_positions()

    def _on_overlay_moved(self, key, pos):
        self._overlay_user_positions[key] = pos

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

    def resizeEvent(self, a0):
        super().resizeEvent(a0)
        self._sync_video_layout()
        self._update_overlay_positions()
