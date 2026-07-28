import math

from PyQt6.QtWidgets import (
    QWidget,
    QVBoxLayout,
    QHBoxLayout,
    QPushButton,
    QLabel,
    QGraphicsView,
    QGraphicsScene,
    QGraphicsProxyWidget,
    QSizePolicy,
    QGraphicsItem,
)
from PyQt6.QtCore import Qt, pyqtSignal, QTimer, QSizeF, QUrl, QPointF, QRectF
from PyQt6.QtGui import QImage, QPainter, QTransform
from PyQt6.QtMultimedia import QMediaPlayer, QAudioOutput
from PyQt6.QtMultimediaWidgets import QGraphicsVideoItem
from widgets.range_slider import RangeSlider
import utils.theme as T


DEFAULT_OVERLAY_STYLE = {"anchor": "top_left", "padding": (20, 20)}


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
    overlay_position_changed = pyqtSignal(str, QPointF)
    selection_changed = pyqtSignal(float, float)

    def __init__(self, parent=None):
        super().__init__(parent)
        self._video_path = None
        self._overlays = {}
        self._overlay_keys = []
        self._overlay_user_geometries = {}
        self._overlay_defaults = {}
        self._source_video_size = QSizeF()
        self._applying_overlay_layout = False
        self._setup_ui()
        self._setup_media_player()
        self.setMinimumSize(640, 360)

    def _setup_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        # Video viewport
        self._scene = QGraphicsScene(self)
        self._view = QGraphicsView(self._scene)
        self._view.setStyleSheet(f"background-color: {T.BG_APP}; border: none;")
        self._view.setRenderHint(QPainter.RenderHint.Antialiasing)
        self._view.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self._view.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self._view.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._view.setDragMode(QGraphicsView.DragMode.NoDrag)
        self._view.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        layout.addWidget(self._view)

        # Transport bar
        controls_bar = QWidget()
        controls_bar.setFixedHeight(44)
        controls_bar.setStyleSheet(
            f"background-color: {T.BG_SURFACE}; border-top: 1px solid {T.BORDER_SUBTLE};"
        )
        controls_layout = QHBoxLayout(controls_bar)
        controls_layout.setContentsMargins(10, 0, 10, 0)
        controls_layout.setSpacing(8)

        # Play / pause button — drawn with Unicode symbols for clarity
        self._play_button = QPushButton()
        self._play_button.setFixedSize(32, 32)
        self._play_button.setText("▶")
        self._play_button.setStyleSheet(
            f"QPushButton {{ background-color: {T.BG_HOVER}; border: 1px solid {T.BORDER_DEFAULT};"
            f" border-radius: 16px; color: {T.TEXT_PRIMARY}; font-size: 11px; }}"
            f"QPushButton:hover {{ background-color: {T.ACCENT_MUTED}; border-color: {T.ACCENT};"
            f" color: {T.ACCENT}; }}"
            f"QPushButton:pressed {{ background-color: {T.ACCENT}; color: #fff; }}"
        )
        self._play_button.clicked.connect(self._on_play_clicked)
        controls_layout.addWidget(self._play_button)

        # Timeline slider
        self._seek_slider = RangeSlider()
        self._seek_slider.setRange(0, 0)
        self._seek_slider.setValues(0, 0)
        self._seek_slider.playhead_pressed.connect(self._on_slider_pressed)
        self._seek_slider.playhead_released.connect(self._on_slider_released)
        self._seek_slider.playhead_moved.connect(self._on_slider_moved)
        self._seek_slider.playhead_change_finished.connect(self._on_slider_seek)
        self._seek_slider.range_changed.connect(self._on_range_changed)
        controls_layout.addWidget(self._seek_slider, stretch=1)

        # Time label
        self._time_label = QLabel("00:00 / 00:00")
        self._time_label.setStyleSheet(f"color: {T.TEXT_SECONDARY}; font-size: 11px;")
        self._time_label.setFixedWidth(90)
        controls_layout.addWidget(self._time_label)

        layout.addWidget(controls_bar)

        self._slider_pressed = False
        self._selection_start = 0.0
        self._selection_end = 0.0

    def _setup_media_player(self):
        self._player = QMediaPlayer()
        self._audio_output = QAudioOutput()
        self._player.setAudioOutput(self._audio_output)

        self._video_item = QGraphicsVideoItem()
        self._video_item.setPos(0, 0)
        self._scene.addItem(self._video_item)
        self._player.setVideoOutput(self._video_item)
        self._video_item.nativeSizeChanged.connect(self._sync_video_layout)
        self._player.mediaStatusChanged.connect(self._on_media_status_changed)

        self._player.positionChanged.connect(self._on_position_changed)
        self._player.durationChanged.connect(self._on_duration_changed)
        self._player.playbackStateChanged.connect(self._on_state_changed)

        self._update_timer = QTimer(self)
        self._update_timer.setInterval(33)
        self._update_timer.timeout.connect(self._update_overlay_positions)

    def _on_position_changed(self, position):
        if not self._slider_pressed:
            self._seek_slider.setPlayheadValue(int(position))
        self._update_time_label()
        self.position_changed.emit(self.current_time)

    def _on_duration_changed(self, duration):
        duration_ms = max(0, int(duration))
        self._seek_slider.setRange(0, duration_ms)
        if self._selection_end <= 0:
            self.set_selection(0.0, duration_ms / 1000.0)
        self._update_time_label()
        self.duration_changed.emit(self.duration)

    def _on_state_changed(self):
        if self._player.playbackState() == QMediaPlayer.PlaybackState.PlayingState:
            self._play_button.setText("⏸")
            self._update_timer.start()
        else:
            self._play_button.setText("▶")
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

    def _on_slider_moved(self, value):
        self._update_time_label_at(value / 1000.0)

    def _on_slider_seek(self, value):
        self.seek(value / 1000.0)

    def _on_range_changed(self, start_ms, end_ms):
        self._selection_start = start_ms / 1000.0
        self._selection_end = end_ms / 1000.0
        self.selection_changed.emit(self._selection_start, self._selection_end)

    def _update_time_label(self):
        self._update_time_label_at(self.current_time)

    def _on_media_status_changed(self, status):
        if status == QMediaPlayer.MediaStatus.LoadedMedia:
            self._sync_video_layout()
            self._player.play()
            QTimer.singleShot(0, self._player.pause)

    def _sync_video_layout(self):
        if self._video_item is None:
            return
        view_size = QSizeF(self._view.viewport().size())
        if view_size.width() < 1 or view_size.height() < 1:
            return
        native_size = self._video_item.nativeSize()
        if native_size.isValid() and native_size.width() >= 1 and native_size.height() >= 1:
            self._source_video_size = QSizeF(native_size)
        source_size = self.get_source_video_size()
        source_aspect = source_size.width() / max(1.0, source_size.height())
        view_aspect = view_size.width() / max(1.0, view_size.height())
        if view_aspect > source_aspect:
            video_height = view_size.height()
            video_width = video_height * source_aspect
        else:
            video_width = view_size.width()
            video_height = video_width / max(0.01, source_aspect)
        video_size = QSizeF(video_width, video_height)
        video_pos = QPointF(
            (view_size.width() - video_width) / 2.0,
            (view_size.height() - video_height) / 2.0,
        )
        self._video_item.setSize(video_size)
        self._video_item.setPos(video_pos)
        bounds = QRectF(QPointF(0, 0), view_size)
        self._scene.setSceneRect(bounds)
        self._view.setSceneRect(bounds)
        self._update_overlay_positions()

    def _update_time_label_at(self, time):
        current_str = self._format_time(time)
        duration_str = self._format_time(self.duration)
        self._time_label.setText(f"{current_str} / {duration_str}")

    @staticmethod
    def _format_time(seconds):
        try:
            value = float(seconds)
        except (TypeError, ValueError):
            value = 0.0
        if not math.isfinite(value):
            value = 0.0

        total_seconds = int(max(0.0, value) + 0.5)
        hours, remainder = divmod(total_seconds, 3600)
        mins, secs = divmod(remainder, 60)
        if hours:
            return f"{hours}:{mins:02d}:{secs:02d}"
        return f"{mins:02d}:{secs:02d}"

    def _update_overlay_positions(self):
        video_scene_rect = self.get_video_scene_rect()

        video_top_left = video_scene_rect.topLeft()
        video_width = video_scene_rect.width()
        video_height = video_scene_rect.height()
        source_size = self.get_source_video_size()
        source_width = max(1.0, source_size.width())
        source_height = max(1.0, source_size.height())
        scene_scale_x = video_width / source_width
        scene_scale_y = video_height / source_height

        default_positions = {}
        default_geometries = {}

        def overlay_intrinsic_size(widget, proxy):
            rect = proxy.boundingRect()
            width = rect.width()
            height = rect.height()
            if width <= 0 or height <= 0:
                widget.adjustSize()
                size = widget.size() if widget.size().isValid() else widget.sizeHint()
                width = size.width()
                height = size.height()
            return max(1.0, width), max(1.0, height)

        def default_geometry_for_size(width, height):
            return {
                "x": 0.0,
                "y": 0.0,
                "width": min(max(1.0, width), source_width),
                "height": min(max(1.0, height), source_height),
            }

        def clamp_geometry(geometry):
            width = min(max(1.0, float(geometry.get("width", 1.0))), source_width)
            height = min(max(1.0, float(geometry.get("height", 1.0))), source_height)
            x = min(max(0.0, float(geometry.get("x", 0.0))), max(0.0, source_width - width))
            y = min(max(0.0, float(geometry.get("y", 0.0))), max(0.0, source_height - height))
            return {"x": x, "y": y, "width": width, "height": height}

        def compute_default_position(key, visited=None):
            if key in default_positions:
                return default_positions[key]

            if visited is None:
                visited = set()
            if key in visited:
                return QPointF(video_top_left.x(), video_top_left.y())
            visited.add(key)

            widget, proxy = self._overlays[key]
            intrinsic_width, intrinsic_height = overlay_intrinsic_size(widget, proxy)
            geometry = default_geometry_for_size(intrinsic_width, intrinsic_height)
            width = geometry["width"]
            height = geometry["height"]

            defaults = self._overlay_defaults.get(key, DEFAULT_OVERLAY_STYLE)
            padding_x, padding_y = defaults.get("padding", (20, 20))
            rel_key = defaults.get("relative_to")
            rel_align = defaults.get("relative_align", "left")

            if rel_key and rel_key in self._overlays:
                rel_pos = compute_default_position(rel_key, visited)
                rel_geometry = default_geometries.get(rel_key)
                rel_width = rel_geometry["width"] if rel_geometry else 0.0
                rel_height = rel_geometry["height"] if rel_geometry else 0.0
                if rel_align == "left":
                    pos = QPointF(
                        rel_pos.x() - width - padding_x,
                        rel_pos.y() + rel_height - height,
                    )
                elif rel_align == "right":
                    pos = QPointF(
                        rel_pos.x() + rel_width + padding_x,
                        rel_pos.y() + rel_height - height,
                    )
                elif rel_align == "top":
                    pos = QPointF(rel_pos.x(), rel_pos.y() - height - padding_y)
                elif rel_align == "bottom":
                    pos = QPointF(rel_pos.x(), rel_pos.y() + rel_height + padding_y)
                else:
                    pos = QPointF(rel_pos.x(), rel_pos.y())
            else:
                anchor = defaults.get("anchor", "top_left")
                if anchor == "bottom_left":
                    pos = QPointF(
                        padding_x,
                        source_height - height - padding_y,
                    )
                elif anchor == "bottom_right":
                    pos = QPointF(
                        source_width - width - padding_x,
                        source_height - height - padding_y,
                    )
                elif anchor == "top_right":
                    pos = QPointF(
                        source_width - width - padding_x,
                        padding_y,
                    )
                else:
                    pos = QPointF(
                        padding_x,
                        padding_y,
                    )

            geometry.update({"x": pos.x(), "y": pos.y()})
            geometry = clamp_geometry(geometry)
            pos = QPointF(geometry["x"], geometry["y"])
            default_geometries[key] = geometry
            default_positions[key] = pos
            return pos

        self._applying_overlay_layout = True
        try:
            for key, (widget, proxy) in self._overlays.items():
                proxy.setVisible(widget.isVisible())

                if key in self._overlay_user_geometries:
                    geometry = clamp_geometry(self._overlay_user_geometries[key])
                else:
                    compute_default_position(key)
                    geometry = default_geometries[key]

                intrinsic_width, intrinsic_height = overlay_intrinsic_size(widget, proxy)
                render_scale_x = geometry["width"] * scene_scale_x / intrinsic_width
                render_scale_y = geometry["height"] * scene_scale_y / intrinsic_height
                proxy.setTransform(QTransform().scale(render_scale_x, render_scale_y))
                proxy.setPos(
                    QPointF(
                        video_top_left.x() + geometry["x"] * scene_scale_x,
                        video_top_left.y() + geometry["y"] * scene_scale_y,
                    )
                )
        finally:
            self._applying_overlay_layout = False

    def refresh_overlay_visibility(self):
        for widget, proxy in self._overlays.values():
            proxy.setVisible(widget.isVisible())

    def relayout_overlays(self):
        self._update_overlay_positions()

    def set_overlay_edit_mode(self, active_key=None, enabled=False):
        for key, (widget, proxy) in self._overlays.items():
            is_active = enabled and key == active_key
            proxy.setFlag(QGraphicsItem.GraphicsItemFlag.ItemIsMovable, is_active)
            proxy.setFlag(QGraphicsItem.GraphicsItemFlag.ItemIsSelectable, is_active)
            if not is_active:
                proxy.setSelected(False)

    def get_overlay_proxy(self, key):
        if key in self._overlays:
            return self._overlays[key][1]
        return None

    def set_overlay_position(self, key, pos):
        self.set_overlay_source_position(key, pos)

    def set_overlay_source_position(self, key, pos):
        proxy = self.get_overlay_proxy(key)
        if proxy is None:
            return
        geometry = self.get_overlay_geometry(key)
        if geometry is None:
            geometry = self._geometry_from_proxy(key)
        geometry["x"] = float(pos.x())
        geometry["y"] = float(pos.y())
        self.set_overlay_geometry(key, geometry)

    def set_overlay_geometry(self, key, geometry, emit_signal=True, clamp=True):
        if key not in self._overlays or not isinstance(geometry, dict):
            return
        if clamp:
            clamped = self._clamp_source_geometry(geometry)
        else:
            clamped = self._normalized_geometry(geometry)
        self._overlay_user_geometries[key] = clamped
        self._update_overlay_positions()
        if emit_signal:
            self.overlay_position_changed.emit(key, QPointF(clamped["x"], clamped["y"]))

    def get_overlay_geometry(self, key):
        if key in self._overlay_user_geometries:
            return self._clamp_source_geometry(self._overlay_user_geometries[key])
        return self._geometry_from_proxy(key)

    def has_source_video_size(self):
        return self._source_video_size.isValid() and self._source_video_size.width() >= 1

    def get_source_video_size(self):
        if self._source_video_size.isValid() and self._source_video_size.width() >= 1:
            return QSizeF(self._source_video_size)
        rect = self._view.viewport().rect()
        if rect.width() >= 1 and rect.height() >= 1:
            return QSizeF(rect.size())
        return QSizeF(1920, 1080)

    def set_source_video_size_for_tests(self, width, height):
        self._source_video_size = QSizeF(max(1.0, float(width)), max(1.0, float(height)))
        self._sync_video_layout()

    def _clamp_source_geometry(self, geometry):
        source_size = self.get_source_video_size()
        source_width = max(1.0, source_size.width())
        source_height = max(1.0, source_size.height())
        normalized = self._normalized_geometry(geometry)
        width = min(normalized["width"], source_width)
        height = min(normalized["height"], source_height)
        x = min(max(0.0, normalized["x"]), max(0.0, source_width - width))
        y = min(max(0.0, normalized["y"]), max(0.0, source_height - height))
        return {"x": x, "y": y, "width": width, "height": height}

    @staticmethod
    def _normalized_geometry(geometry):
        width = max(1.0, float(geometry.get("width", 1.0)))
        height = max(1.0, float(geometry.get("height", 1.0)))
        x = max(0.0, float(geometry.get("x", 0.0)))
        y = max(0.0, float(geometry.get("y", 0.0)))
        return {"x": x, "y": y, "width": width, "height": height}

    def _geometry_from_proxy(self, key):
        proxy = self.get_overlay_proxy(key)
        if proxy is None:
            return None
        widget = self.get_overlay(key)
        size = widget.size() if widget is not None and widget.size().isValid() else proxy.size()
        if not size.isValid() or size.width() < 1 or size.height() < 1:
            size = proxy.boundingRect().size()
        video_rect = self.get_video_scene_rect()
        source_size = self.get_source_video_size()
        scale_x = source_size.width() / max(1.0, video_rect.width())
        scale_y = source_size.height() / max(1.0, video_rect.height())
        pos = proxy.pos()
        transform = proxy.transform()
        return self._clamp_source_geometry(
            {
                "x": (pos.x() - video_rect.left()) * scale_x,
                "y": (pos.y() - video_rect.top()) * scale_y,
                "width": max(1.0, size.width() * transform.m11() * scale_x),
                "height": max(1.0, size.height() * transform.m22() * scale_y),
            }
        )

    def get_video_scene_rect(self):
        if self._video_item is not None:
            rect = self._video_item.sceneBoundingRect()
            if rect.width() >= 1 and rect.height() >= 1:
                return rect

        view_rect = self._view.viewport().rect()
        top_left = self._view.mapToScene(view_rect.topLeft())
        bottom_right = self._view.mapToScene(view_rect.bottomRight())
        rect = QRectF(top_left, bottom_right).normalized()
        if rect.width() < 1 or rect.height() < 1:
            rect = QRectF(QPointF(0, 0), QSizeF(view_rect.size()))
        return rect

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
        self._source_video_size = QSizeF()
        self._selection_start = 0.0
        self._selection_end = 0.0
        self._seek_slider.setValues(0, 0)
        self._sync_video_layout()

    def play(self):
        self._player.play()

    def pause(self):
        self._player.pause()

    def stop(self):
        self._player.stop()

    def seek(self, time_seconds):
        self._player.setPosition(int(time_seconds * 1000))

    def set_selection(self, start_seconds, end_seconds):
        start_seconds = max(0.0, start_seconds)
        end_seconds = max(start_seconds, end_seconds)
        duration_seconds = max(0.0, self.duration)
        end_seconds = min(end_seconds, duration_seconds)
        start_seconds = min(start_seconds, end_seconds)
        self._selection_start = start_seconds
        self._selection_end = end_seconds
        self._seek_slider.setValues(int(start_seconds * 1000), int(end_seconds * 1000))

    def get_selection(self):
        return self._selection_start, self._selection_end

    def set_playback_rate(self, rate):
        clamped_rate = max(0.5, min(2.0, rate))
        self._player.setPlaybackRate(clamped_rate)

    def get_frame_at_time(self, time):
        return QImage()

    def add_overlay(self, widget, key=None, default=None):
        proxy = OverlayProxy()
        proxy.setWidget(widget)
        proxy.setFlag(QGraphicsItem.GraphicsItemFlag.ItemIsMovable, False)
        proxy.setFlag(QGraphicsItem.GraphicsItemFlag.ItemIsSelectable, False)
        self._scene.addItem(proxy)

        if key is None:
            key = f"overlay_{len(self._overlays)}"

        self._overlays[key] = (widget, proxy)
        self._overlay_keys.append(key)
        if default is None:
            default = DEFAULT_OVERLAY_STYLE
        self._overlay_defaults[key] = default
        proxy.position_changed.connect(lambda pos, k=key: self._on_overlay_moved(k, pos))
        widget.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        self._update_overlay_positions()

    def _on_overlay_moved(self, key, pos):
        if self._applying_overlay_layout:
            return
        geometry = self.get_overlay_geometry(key)
        if geometry is None:
            return
        video_rect = self.get_video_scene_rect()
        source_size = self.get_source_video_size()
        geometry["x"] = (
            (pos.x() - video_rect.left()) * source_size.width() / max(1.0, video_rect.width())
        )
        geometry["y"] = (
            (pos.y() - video_rect.top()) * source_size.height() / max(1.0, video_rect.height())
        )
        self._overlay_user_geometries[key] = self._clamp_source_geometry(geometry)
        self._update_overlay_positions()
        clamped = self._overlay_user_geometries[key]
        self.overlay_position_changed.emit(key, QPointF(clamped["x"], clamped["y"]))

    def remove_overlay(self, widget):
        for key, (w, proxy) in list(self._overlays.items()):
            if w is widget:
                self._scene.removeItem(proxy)
                del self._overlays[key]
                if key in self._overlay_keys:
                    self._overlay_keys.remove(key)
                self._overlay_user_geometries.pop(key, None)
                self._overlay_defaults.pop(key, None)
                widget.setParent(None)
                break

    def clear_overlays(self):
        for widget, proxy in list(self._overlays.values()):
            self._scene.removeItem(proxy)
            widget.setParent(None)
        self._overlays.clear()
        self._overlay_keys.clear()
        self._overlay_user_geometries.clear()
        self._overlay_defaults.clear()

    def get_overlay(self, key):
        if key in self._overlays:
            return self._overlays[key][0]
        return None

    def resizeEvent(self, a0):
        super().resizeEvent(a0)
        self._sync_video_layout()
        self._update_overlay_positions()
