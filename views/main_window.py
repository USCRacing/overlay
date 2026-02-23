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
)
from PyQt6.QtCore import Qt
from .video_player import VideoPlayer
from .settings_panel import SettingsPanel


class MainWindow(QMainWindow):
    def __init__(self, config=None):
        super().__init__()
        self._config = config
        self._telemetry_data = None
        self._video_path = None
        self._ld_path = None
        self._sync_offset = 0.0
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

        self._settings_panel = SettingsPanel()
        main_layout.addWidget(self._settings_panel)

        content_splitter = QSplitter(Qt.Orientation.Horizontal)
        content_splitter.setStyleSheet(
            "QSplitter::handle { background-color: #3a3a3a; }"
        )

        center_widget = QWidget()
        center_layout = QVBoxLayout(center_widget)
        center_layout.setContentsMargins(8, 8, 8, 8)
        center_layout.setSpacing(8)

        self._video_player = VideoPlayer()
        self._video_player.position_changed.connect(self._on_position_changed)
        center_layout.addWidget(self._video_player, stretch=1)

        bottom_widget = QWidget()
        bottom_layout = QVBoxLayout(bottom_widget)
        bottom_layout.setContentsMargins(0, 0, 0, 0)
        bottom_layout.setSpacing(8)

        channels_group = QGroupBox("Channels")
        channels_layout = QHBoxLayout(channels_group)
        self._channel_checkboxes = {}
        for name in ["RPM", "Speed", "Throttle", "Brake", "Steering", "LatG", "LonG"]:
            cb = QCheckBox(name)
            cb.setChecked(True)
            cb.stateChanged.connect(self._on_channel_toggled)
            self._channel_checkboxes[name] = cb
            channels_layout.addWidget(cb)
        bottom_layout.addWidget(channels_group)

        timeline_group = QGroupBox("Timeline")
        timeline_layout = QVBoxLayout(timeline_group)
        self._timeline_label = QLabel("Position: 00:00.000")
        timeline_layout.addWidget(self._timeline_label)
        bottom_layout.addWidget(timeline_group)

        center_layout.addWidget(bottom_widget)

        content_splitter.addWidget(center_widget)

        right_widget = QWidget()
        right_widget.setFixedWidth(300)
        right_layout = QVBoxLayout(right_widget)
        right_layout.setContentsMargins(8, 8, 8, 8)
        right_layout.setSpacing(8)

        overlays_label = QLabel("Overlays")
        overlays_label.setStyleSheet("font-size: 14px; font-weight: bold;")
        right_layout.addWidget(overlays_label)

        overlays_scroll = QScrollArea()
        overlays_scroll.setWidgetResizable(True)
        overlays_container = QWidget()
        overlays_container_layout = QVBoxLayout(overlays_container)
        overlays_container_layout.setSpacing(8)

        self._overlay_widgets = {}
        overlay_names = ["RPM Gauge", "GG Diagram", "Pedal Bars", "GPS Track"]
        for name in overlay_names:
            group = QGroupBox(name)
            group_layout = QVBoxLayout(group)
            for prop in ["Position", "Scale", "Opacity"]:
                cb = QCheckBox(prop)
                cb.setChecked(True)
                group_layout.addWidget(cb)
            overlays_container_layout.addWidget(group)
            self._overlay_widgets[name] = group

        overlays_container_layout.addStretch()
        overlays_scroll.setWidget(overlays_container)
        right_layout.addWidget(overlays_scroll)

        content_splitter.addWidget(right_widget)
        content_splitter.setSizes([1100, 300])

        main_layout.addWidget(content_splitter)

        status_bar = QStatusBar()
        self.setStatusBar(status_bar)
        self._status_label = QLabel("No files loaded")
        status_bar.addWidget(self._status_label)

    def _on_position_changed(self, time):
        mins = int(time // 60)
        secs = time % 60
        self._timeline_label.setText(f"Position: {mins:02d}:{secs:06.3f}")

    def _on_channel_toggled(self, state):
        pass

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
        if self._ld_path:
            from models.telemetry_data import TelemetryData

            self._telemetry_data = TelemetryData()
            self._telemetry_data.load_from_ld(self._ld_path)
            channels = self._telemetry_data.get_channel_names()
            self._settings_panel.set_channels(channels)
            self._update_status()

    def sync_telemetry(self):
        pass

    def export_video(self):
        file_path, _ = QFileDialog.getSaveFileName(
            self, "Export Video", "", "MP4 Files (*.mp4);;All Files (*)"
        )
        if file_path:
            pass

    def _update_status(self):
        parts = []
        if self._ld_path:
            import os

            parts.append(f"LD: {os.path.basename(self._ld_path)}")
        if self._video_path:
            import os

            parts.append(f"Video: {os.path.basename(self._video_path)}")
        if self._sync_offset != 0:
            parts.append(f"Sync: {self._sync_offset:.3f}s")
        self._status_label.setText(" | ".join(parts) if parts else "No files loaded")
