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
    QGroupBox,
    QScrollArea,
    QFrame,
    QLineEdit,
    QStackedWidget,
)
from PyQt6.QtCore import Qt, QPointF
from PyQt6.QtGui import QColor
from .video_player import VideoPlayer
from .settings_panel import SettingsPanel
from widgets.rpm_gauge import RpmGauge
from widgets.gg_diagram import GGDiagram
from widgets.pedal_bar import PedalBar
from widgets.gps_track import GPSTrack
from widgets.multi_channel_plot import MultiChannelPlot
import numpy as np


CHANNEL_COLORS = {
    "RPM": (52, 152, 219),
    "Speed": (46, 204, 113),
    "Throttle": (26, 188, 156),
    "Brake": (231, 76, 60),
    "Steering": (155, 89, 182),
    "LatG": (241, 196, 15),
    "LonG": (230, 126, 34),
    "Gear": (149, 165, 166),
}

CHANNEL_PATTERNS = {
    "RPM": ["engine.speed", "engine speed", "rpm"],
    "Speed": ["speed", "vehicle speed"],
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


class OverlayAdapter:
    def __init__(self, key, widget, video_player):
        self._key = key
        self._widget = widget
        self._video_player = video_player
        self._channel = None

    @property
    def enabled(self):
        return self._widget.isVisible()

    @property
    def position(self):
        proxy = self._video_player.get_overlay_proxy(self._key)
        if proxy is None:
            return (0.0, 0.0)
        bounds = self._video_player.get_video_scene_rect()
        size = (
            self._widget.size()
            if self._widget.size().isValid()
            else self._widget.sizeHint()
        )
        available_w = max(1.0, bounds.width() - size.width())
        available_h = max(1.0, bounds.height() - size.height())
        pos = proxy.pos()
        x = (pos.x() - bounds.left()) / available_w
        y = (pos.y() - bounds.top()) / available_h
        return (max(0.0, min(1.0, x)), max(0.0, min(1.0, y)))

    @property
    def scale(self):
        proxy = self._video_player.get_overlay_proxy(self._key)
        return proxy.scale() if proxy is not None else 1.0

    @property
    def opacity(self):
        proxy = self._video_player.get_overlay_proxy(self._key)
        return proxy.opacity() if proxy is not None else 1.0

    @property
    def channel(self):
        return self._channel

    def set_enabled(self, enabled):
        self._widget.setVisible(enabled)
        self._video_player.refresh_overlay_visibility()

    def set_position(self, x, y):
        proxy = self._video_player.get_overlay_proxy(self._key)
        if proxy is None:
            return
        bounds = self._video_player.get_video_scene_rect()
        size = (
            self._widget.size()
            if self._widget.size().isValid()
            else self._widget.sizeHint()
        )
        available_w = max(0.0, bounds.width() - size.width())
        available_h = max(0.0, bounds.height() - size.height())
        x = max(0.0, min(1.0, x))
        y = max(0.0, min(1.0, y))
        pos = QPointF(bounds.left() + available_w * x, bounds.top() + available_h * y)
        self._video_player.set_overlay_position(self._key, pos)

    def set_scale(self, scale):
        proxy = self._video_player.get_overlay_proxy(self._key)
        if proxy is None:
            return
        proxy.setScale(scale)

    def set_opacity(self, opacity):
        proxy = self._video_player.get_overlay_proxy(self._key)
        if proxy is None:
            return
        proxy.setOpacity(opacity)

    def set_channel(self, channel_name):
        self._channel = channel_name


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
        self._edit_overlay_key = None
        self._edit_original_pos = None
        self._overlay_enabled = {
            "rpm": True,
            "gg": True,
            "pedal": True,
            "gps": True,
        }
        self._setup_ui()
        if config:
            self.setMinimumSize(config.WINDOW_MIN_WIDTH, config.WINDOW_MIN_HEIGHT)
        else:
            self.setMinimumSize(1400, 900)

    def _setup_ui(self):
        self.setWindowTitle("Telemetry Overlay")
        self.setStyleSheet("""
            QMainWindow {
                background-color: #1a1a1a;
            }
            QWidget {
                background-color: #1a1a1a;
                color: #ffffff;
            }
            QPushButton {
                background-color: #3a3a3a;
                border: 1px solid #4a4a4a;
                padding: 8px 16px;
                border-radius: 4px;
                color: #ffffff;
            }
            QPushButton:hover {
                background-color: #4a4a4a;
            }
            QPushButton:pressed {
                background-color: #2a2a2a;
            }
            QPushButton:checked {
                background-color: #ff6b35;
                border: 1px solid #ff6b35;
            }
            QToolBar {
                background-color: #2d2d2d;
                border: none;
                spacing: 8px;
                padding: 4px;
            }
            QGroupBox {
                border: 1px solid #3a3a3a;
                border-radius: 4px;
                margin-top: 12px;
                padding-top: 8px;
            }
            QGroupBox::title {
                subcontrol-origin: margin;
                left: 10px;
                padding: 0 5px;
            }
            QScrollArea {
                border: none;
            }
            QCheckBox {
                spacing: 8px;
            }
            QCheckBox::indicator {
                width: 16px;
                height: 16px;
                border-radius: 3px;
                border: 1px solid #4a4a4a;
                background-color: #2a2a2a;
            }
            QCheckBox::indicator:checked {
                background-color: #4a9eff;
                border: 1px solid #4a9eff;
            }
            QSplitter::handle {
                background-color: #3a3a3a;
            }
        """)

        toolbar = QToolBar("Main Toolbar")
        toolbar.setMovable(False)
        self.addToolBar(toolbar)

        ld_button = QPushButton("LD File...")
        ld_button.clicked.connect(lambda: self.load_ld_file())
        toolbar.addWidget(ld_button)

        video_button = QPushButton("Video File...")
        video_button.clicked.connect(lambda: self.load_video_file())
        toolbar.addWidget(video_button)

        parse_button = QPushButton("Parse")
        parse_button.clicked.connect(lambda: self.parse_data())
        toolbar.addWidget(parse_button)

        sync_button = QPushButton("Sync")
        sync_button.clicked.connect(lambda: self.sync_telemetry())
        toolbar.addWidget(sync_button)

        export_button = QPushButton("Export")
        export_button.clicked.connect(lambda: self.export_video())
        toolbar.addWidget(export_button)

        central_widget = QWidget()
        self.setCentralWidget(central_widget)

        main_layout = QHBoxLayout(central_widget)
        main_layout.setContentsMargins(0, 0, 0, 0)
        main_layout.setSpacing(0)

        content_splitter = QSplitter(Qt.Orientation.Horizontal)
        content_splitter.setHandleWidth(2)

        center_widget = QWidget()
        center_layout = QVBoxLayout(center_widget)
        center_layout.setContentsMargins(8, 8, 8, 8)
        center_layout.setSpacing(8)

        self._video_player = VideoPlayer()
        self._video_player.position_changed.connect(self._on_position_changed)
        center_layout.addWidget(self._video_player, stretch=2)

        bottom_widget = QWidget()
        bottom_layout = QVBoxLayout(bottom_widget)
        bottom_layout.setContentsMargins(0, 0, 0, 0)
        bottom_layout.setSpacing(8)

        plots_group = QGroupBox("Telemetry Plots")
        plots_layout = QVBoxLayout(plots_group)
        plots_layout.setContentsMargins(4, 4, 4, 4)
        self._multi_plot = MultiChannelPlot()
        plots_layout.addWidget(self._multi_plot)
        self._multi_plot.time_clicked.connect(self._on_plot_time_clicked)
        bottom_layout.addWidget(plots_group, stretch=1)

        center_layout.addWidget(bottom_widget, stretch=1)

        content_splitter.addWidget(center_widget)

        right_widget = QWidget()
        right_widget.setFixedWidth(300)
        right_layout = QVBoxLayout(right_widget)
        right_layout.setContentsMargins(8, 8, 8, 8)
        right_layout.setSpacing(8)

        self._right_stack = QStackedWidget()
        right_layout.addWidget(self._right_stack)

        self._default_panel = QWidget()
        default_layout = QVBoxLayout(self._default_panel)
        default_layout.setContentsMargins(0, 0, 0, 0)
        default_layout.setSpacing(8)

        overlays_group = QGroupBox("Overlays")
        overlays_toggle_layout = QVBoxLayout(overlays_group)

        self._overlay_checkboxes = {}
        self._overlay_edit_buttons = {}
        for name, key in [
            ("RPM Gauge", "rpm"),
            ("G-G Diagram", "gg"),
            ("Pedal Bars", "pedal"),
            ("GPS Track", "gps"),
        ]:
            row = QHBoxLayout()
            cb = QCheckBox(name)
            cb.setChecked(True)
            cb.stateChanged.connect(
                lambda state, k=key: self._on_overlay_toggled(k, state)
            )
            edit_button = QPushButton("Edit")
            edit_button.clicked.connect(
                lambda _checked, k=key: self._start_overlay_edit(k)
            )
            self._overlay_checkboxes[key] = cb
            self._overlay_edit_buttons[key] = edit_button
            row.addWidget(cb)
            row.addStretch()
            row.addWidget(edit_button)
            overlays_toggle_layout.addLayout(row)
        default_layout.addWidget(overlays_group)

        info_group = QGroupBox("Session Info")
        info_layout = QVBoxLayout(info_group)
        self._info_label = QLabel("No data loaded")
        self._info_label.setWordWrap(True)
        info_layout.addWidget(self._info_label)
        self._info_expanded = True
        self._info_toggle_button = QPushButton("Less Info")
        self._info_toggle_button.clicked.connect(self._toggle_info)
        info_layout.addWidget(self._info_toggle_button)
        default_layout.addWidget(info_group)

        self._channels_group = QGroupBox("Channels")
        channels_layout = QVBoxLayout(self._channels_group)
        channels_layout.setContentsMargins(8, 8, 8, 8)
        channels_layout.setSpacing(6)

        channels_header = QHBoxLayout()
        channels_label = QLabel("Select channels to plot")
        channels_label.setStyleSheet("color: #cccccc;")
        channels_header.addWidget(channels_label)
        channels_header.addStretch()
        channels_layout.addLayout(channels_header)

        self._channel_search = QLineEdit()
        self._channel_search.setPlaceholderText("Search channels...")
        self._channel_search.textChanged.connect(self._apply_channel_filter)
        channels_layout.addWidget(self._channel_search)

        self._channels_scroll = QScrollArea()
        self._channels_scroll.setWidgetResizable(True)
        self._channels_scroll.setHorizontalScrollBarPolicy(
            Qt.ScrollBarPolicy.ScrollBarAlwaysOff
        )
        self._channels_scroll.setFrameShape(QFrame.Shape.NoFrame)

        self._channels_content = QWidget()
        self._channels_content_layout = QVBoxLayout(self._channels_content)
        self._channels_content_layout.setContentsMargins(0, 0, 0, 0)
        self._channels_content_layout.setSpacing(4)
        self._channels_content_layout.addStretch()

        self._channels_scroll.setWidget(self._channels_content)
        channels_layout.addWidget(self._channels_scroll)

        self._channel_checkboxes = {}
        self._all_channel_names = []
        default_layout.addWidget(self._channels_group, stretch=1)

        self._right_stack.addWidget(self._default_panel)

        self._edit_panel = QWidget()
        edit_layout = QVBoxLayout(self._edit_panel)
        edit_layout.setContentsMargins(0, 0, 0, 0)
        edit_layout.setSpacing(8)

        self._settings_panel = SettingsPanel()
        self._settings_panel.set_toggle_visible(False)
        edit_layout.addWidget(self._settings_panel, stretch=1)

        edit_buttons_layout = QHBoxLayout()
        self._edit_back_button = QPushButton("Back")
        self._edit_back_button.clicked.connect(self._cancel_overlay_edit)
        self._edit_save_button = QPushButton("Save")
        self._edit_save_button.clicked.connect(self._save_overlay_edit)
        edit_buttons_layout.addWidget(self._edit_back_button)
        edit_buttons_layout.addStretch()
        edit_buttons_layout.addWidget(self._edit_save_button)
        edit_layout.addLayout(edit_buttons_layout)

        self._right_stack.addWidget(self._edit_panel)
        self._right_stack.setCurrentWidget(self._default_panel)

        content_splitter.addWidget(right_widget)
        content_splitter.setSizes([1100, 300])

        main_layout.addWidget(content_splitter)

        status_bar = QStatusBar()
        self.setStatusBar(status_bar)
        self._status_label = QLabel("No files loaded")
        status_bar.addWidget(self._status_label)

        self._create_overlay_widgets()

    def _create_overlay_widgets(self):
        self._overlays["rpm"] = RpmGauge()
        self._overlays["gg"] = GGDiagram()
        self._overlays["pedal"] = PedalBar()
        self._overlays["gps"] = GPSTrack()

        for key, widget in self._overlays.items():
            widget.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
            widget.setVisible(self._overlay_enabled.get(key, True))
            self._video_player.add_overlay(widget, key)
        self._video_player.refresh_overlay_visibility()

    def _on_position_changed(self, time):
        mins = int(time // 60)
        secs = time % 60
        self._timeline_label = self.findChild(QLabel, "")

        telemetry_time = time + self._sync_offset
        self._update_overlays_at_time(telemetry_time)
        self._multi_plot.set_current_time(telemetry_time)

    def _update_overlays_at_time(self, time):
        if self._telemetry_data is None:
            return

        values = self._telemetry_data.get_values_at_time(time)

        if "rpm" in self._overlays and self._overlay_enabled["rpm"]:
            rpm_channel = self._channel_map.get("RPM")
            if rpm_channel and rpm_channel in values:
                rpm_val = values[rpm_channel]
                if rpm_val is not None:
                    self._overlays["rpm"].set_rpm(rpm_val)

        if "gg" in self._overlays and self._overlay_enabled["gg"]:
            lat_g = 0.0
            lon_g = 0.0
            lat_channel = self._channel_map.get("LatG")
            lon_channel = self._channel_map.get("LonG")
            if (
                lat_channel
                and lat_channel in values
                and values[lat_channel] is not None
            ):
                lat_g = values[lat_channel]
            if (
                lon_channel
                and lon_channel in values
                and values[lon_channel] is not None
            ):
                lon_g = values[lon_channel]
            self._overlays["gg"].set_g_values(lat_g, lon_g)

        if "pedal" in self._overlays and self._overlay_enabled["pedal"]:
            throttle = 0
            brake = 0
            throttle_channel = self._channel_map.get("Throttle")
            brake_channel = self._channel_map.get("Brake")
            if (
                throttle_channel
                and throttle_channel in values
                and values[throttle_channel] is not None
            ):
                throttle = values[throttle_channel]
            if (
                brake_channel
                and brake_channel in values
                and values[brake_channel] is not None
            ):
                brake = values[brake_channel]
            if throttle <= 1.5:
                throttle *= 100
            if brake <= 1.5:
                brake *= 100
            self._overlays["pedal"].set_throttle(throttle)
            self._overlays["pedal"].set_brake(brake)

        if "gps" in self._overlays and self._overlay_enabled["gps"]:
            self._overlays["gps"].set_current_time(time)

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
        self._overlay_enabled[key] = state == Qt.CheckState.Checked.value
        if key in self._overlays:
            self._overlays[key].setVisible(self._overlay_enabled[key])
        self._video_player.refresh_overlay_visibility()
        if key in self._overlay_edit_buttons:
            self._overlay_edit_buttons[key].setEnabled(self._overlay_enabled[key])
        if not self._overlay_enabled[key] and self._edit_overlay_key == key:
            self._cancel_overlay_edit()

    def _start_overlay_edit(self, key):
        if key not in self._overlays or not self._overlay_enabled.get(key, False):
            return
        self._edit_overlay_key = key
        proxy = self._video_player.get_overlay_proxy(key)
        self._edit_original_pos = proxy.pos() if proxy is not None else None
        adapter = OverlayAdapter(key, self._overlays[key], self._video_player)
        self._settings_panel.set_overlay(adapter)
        self._video_player.set_overlay_edit_mode(key, True)
        self._right_stack.setCurrentWidget(self._edit_panel)

    def _save_overlay_edit(self):
        self._exit_overlay_edit(save=True)

    def _cancel_overlay_edit(self):
        if self._edit_overlay_key and self._edit_original_pos is not None:
            self._video_player.set_overlay_position(
                self._edit_overlay_key, self._edit_original_pos
            )
        self._exit_overlay_edit(save=False)

    def _exit_overlay_edit(self, save):
        self._video_player.set_overlay_edit_mode(None, False)
        self._settings_panel.set_overlay(None)
        self._edit_overlay_key = None
        self._edit_original_pos = None
        self._right_stack.setCurrentWidget(self._default_panel)

    def _on_plot_time_clicked(self, time):
        video_time = time - self._sync_offset
        self._video_player.seek(max(0, video_time))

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
            self._video_player.load_video(file_path)
            self._update_status()

    def parse_data(self):
        if not self._ld_path:
            return

        from models.telemetry_data import TelemetryData

        self._telemetry_data = TelemetryData()
        self._telemetry_data.load_from_ld(self._ld_path)

        self._multi_plot.clear_all()
        self._map_channels()
        self._setup_gps_track()
        self._populate_channel_checkboxes(self._telemetry_data.get_channel_names())
        self._update_info_panel()
        self._settings_panel.set_channels(self._telemetry_data.get_channel_names())
        self._update_status()

    def _map_channels(self):
        self._channel_map = {}
        if self._telemetry_data is None:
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
            "Speed": ["speed", "vehicle speed"],
            "Steering": ["steering", "steer", "steer angle"],
        }

        for key, patterns in preferred.items():
            match = self._find_channel_by_patterns(patterns)
            if match:
                self._channel_map[key] = match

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

        if lat_channel and lon_channel:
            lat_data = self._telemetry_data.get_channel(lat_channel)
            lon_data = self._telemetry_data.get_channel(lon_channel)

            if lat_data and lon_data:
                time_array = lat_data.get_time_array()
                self._overlays["gps"].set_track_data(
                    lat_data.data, lon_data.data, time_array
                )
                self._overlay_checkboxes["gps"].setEnabled(True)
                if "gps" in self._overlay_edit_buttons:
                    self._overlay_edit_buttons["gps"].setEnabled(True)
            else:
                self._overlay_checkboxes["gps"].setEnabled(False)
                if "gps" in self._overlay_edit_buttons:
                    self._overlay_edit_buttons["gps"].setEnabled(False)
                self._overlays["gps"].setVisible(False)
                self._overlay_enabled["gps"] = False
        else:
            self._overlay_checkboxes["gps"].setEnabled(False)
            if "gps" in self._overlay_edit_buttons:
                self._overlay_edit_buttons["gps"].setEnabled(False)
            self._overlays["gps"].setVisible(False)
            self._overlay_enabled["gps"] = False

    def _populate_channel_checkboxes(self, channel_names):
        self._all_channel_names = sorted(channel_names, key=lambda v: v.lower())
        self._apply_channel_filter()

    def _apply_channel_filter(self):
        filter_text = self._channel_search.text().strip().lower()
        selected = {
            name for name, cb in self._channel_checkboxes.items() if cb.isChecked()
        }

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

        for name in self._all_channel_names:
            if filter_text and filter_text not in name.lower():
                continue
            cb = QCheckBox(name)
            cb.setChecked(name in selected)
            cb.stateChanged.connect(
                lambda state, n=name: self._on_channel_toggled(n, state)
            )
            self._channel_checkboxes[name] = cb
            self._channels_content_layout.addWidget(cb)

        self._channels_content_layout.addStretch()

    def _toggle_info(self):
        self._info_expanded = not self._info_expanded
        self._info_toggle_button.setText(
            "Less Info" if self._info_expanded else "More Info"
        )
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

        lines = []
        lines.append(f"Duration: {self._telemetry_data.duration:.1f}s")
        lines.append(f"Channels: {len(self._telemetry_data.get_channel_names())}")

        if self._info_expanded:
            metadata = self._telemetry_data.metadata
            if self._ld_path:
                import os

                lines.append(f"LD File: {os.path.basename(self._ld_path)}")
            if self._video_path:
                import os

                lines.append(f"Video File: {os.path.basename(self._video_path)}")
            if metadata.get("driver"):
                lines.append(f"Driver: {metadata['driver']}")
            if metadata.get("vehicle"):
                lines.append(f"Vehicle: {metadata['vehicle']}")
            if metadata.get("venue"):
                lines.append(f"Venue: {metadata['venue']}")
            if metadata.get("datetime"):
                lines.append(f"Date: {metadata['datetime']}")
            if metadata.get("short_comment"):
                lines.append(f"Comment: {metadata['short_comment']}")
            if metadata.get("event_name"):
                lines.append(f"Event: {metadata['event_name']}")
            if metadata.get("event_session"):
                lines.append(f"Session: {metadata['event_session']}")
            if metadata.get("event_comment"):
                lines.append(f"Event Note: {metadata['event_comment']}")

        self._info_label.setText("\n".join(lines))

    def sync_telemetry(self):
        from PyQt6.QtWidgets import QInputDialog

        current_time = self._video_player.current_time
        value, ok = QInputDialog.getDouble(
            self,
            "Sync Telemetry",
            "Enter telemetry time at current video position (seconds):",
            current_time,
            0,
            self._telemetry_data.duration if self._telemetry_data else 3600,
            3,
        )
        if ok:
            self._sync_offset = value - current_time
            self._update_status()

    def export_video(self):
        file_path, _ = QFileDialog.getSaveFileName(
            self, "Export Video", "", "MP4 Files (*.mp4);;All Files (*)"
        )
        if file_path:
            from PyQt6.QtWidgets import QMessageBox

            QMessageBox.information(self, "Export", "Video export not yet implemented")

    def _update_status(self):
        parts = []
        if self._ld_path:
            import os

            parts.append(f"LD: {os.path.basename(self._ld_path)}")
        if self._video_path:
            import os

            parts.append(f"Video: {os.path.basename(self._video_path)}")
        if self._sync_offset != 0:
            parts.append(f"Sync: {self._sync_offset:+.3f}s")
        self._status_label.setText(" | ".join(parts) if parts else "No files loaded")
