from PyQt6.QtWidgets import (
    QWidget,
    QVBoxLayout,
    QLabel,
    QSlider,
    QComboBox,
    QCheckBox,
    QFrame,
    QPushButton,
)
from PyQt6.QtCore import Qt, pyqtSignal


class SettingsPanel(QWidget):
    overlay_updated = pyqtSignal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self._overlay = None
        self._setup_ui()
        self.setFixedWidth(250)

    def _setup_ui(self):
        self.setStyleSheet("""
            QWidget {
                background-color: #2d2d2d;
                color: #ffffff;
            }
            QSlider::groove:horizontal {
                border: 1px solid #999999;
                height: 8px;
                background: #1a1a1a;
                margin: 2px 0;
                border-radius: 4px;
            }
            QSlider::handle:horizontal {
                background: #4a9eff;
                border: 1px solid #4a9eff;
                width: 18px;
                margin: -5px 0;
                border-radius: 9px;
            }
            QComboBox {
                background-color: #1a1a1a;
                border: 1px solid #4a4a4a;
                padding: 5px;
                border-radius: 3px;
            }
            QComboBox::drop-down {
                border: none;
            }
            QComboBox QAbstractItemView {
                background-color: #1a1a1a;
                selection-background-color: #4a9eff;
            }
            QCheckBox {
                spacing: 8px;
            }
            QCheckBox::indicator {
                width: 18px;
                height: 18px;
                border-radius: 3px;
                border: 1px solid #4a4a4a;
                background-color: #1a1a1a;
            }
            QCheckBox::indicator:checked {
                background-color: #4a9eff;
                border: 1px solid #4a9eff;
            }
        """)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(12, 12, 12, 12)
        layout.setSpacing(12)

        title = QLabel("Overlay Settings")
        title.setStyleSheet("font-size: 16px; font-weight: bold;")
        layout.addWidget(title)

        line = QFrame()
        line.setFrameShape(QFrame.Shape.HLine)
        line.setStyleSheet("background-color: #4a4a4a;")
        layout.addWidget(line)

        self._enabled_checkbox = QCheckBox("Enabled")
        self._enabled_checkbox.setChecked(True)
        self._enabled_checkbox.stateChanged.connect(self._on_enabled_changed)
        layout.addWidget(self._enabled_checkbox)

        self._x_slider = self._create_slider("X Position", 0, 100, 0)
        layout.addLayout(self._x_slider[0])
        self._x_slider[1].valueChanged.connect(self._on_position_changed)

        self._y_slider = self._create_slider("Y Position", 0, 100, 0)
        layout.addLayout(self._y_slider[0])
        self._y_slider[1].valueChanged.connect(self._on_position_changed)

        self._scale_slider = self._create_slider("Scale", 50, 200, 100)
        layout.addLayout(self._scale_slider[0])
        self._scale_slider[1].valueChanged.connect(self._on_scale_changed)

        self._opacity_slider = self._create_slider("Opacity", 0, 100, 100)
        layout.addLayout(self._opacity_slider[0])
        self._opacity_slider[1].valueChanged.connect(self._on_opacity_changed)

        channel_label = QLabel("Channel")
        channel_label.setStyleSheet("margin-top: 8px;")
        layout.addWidget(channel_label)

        self._channel_combo = QComboBox()
        self._channel_combo.addItem("None")
        self._channel_combo.currentTextChanged.connect(self._on_channel_changed)
        layout.addWidget(self._channel_combo)

        layout.addStretch()

        self._toggle_button = QPushButton("<< Hide")
        self._toggle_button.setStyleSheet("""
            QPushButton {
                background-color: #4a9eff;
                border: none;
                padding: 8px;
                border-radius: 4px;
                font-weight: bold;
            }
            QPushButton:hover {
                background-color: #3a8eef;
            }
        """)
        self._toggle_button.clicked.connect(self._on_toggle)
        layout.addWidget(self._toggle_button)

        self._collapsed = False

    def _create_slider(self, label_text, min_val, max_val, default_val):
        container = QVBoxLayout()
        label = QLabel(f"{label_text}: {default_val}%")
        container.addWidget(label)

        slider = QSlider(Qt.Orientation.Horizontal)
        slider.setRange(min_val, max_val)
        slider.setValue(default_val)
        slider.valueChanged.connect(lambda v: label.setText(f"{label_text}: {v}%"))
        container.addWidget(slider)

        return container, slider, label

    def _on_enabled_changed(self, state):
        if self._overlay:
            self._overlay.set_enabled(state == Qt.CheckState.Checked.value)
            self.overlay_updated.emit()

    def _on_position_changed(self):
        if self._overlay:
            self._overlay.set_position(
                self._x_slider[1].value() / 100.0, self._y_slider[1].value() / 100.0
            )
            self.overlay_updated.emit()

    def _on_scale_changed(self, value):
        if self._overlay:
            self._overlay.set_scale(value / 100.0)
            self.overlay_updated.emit()

    def _on_opacity_changed(self, value):
        if self._overlay:
            self._overlay.set_opacity(value / 100.0)
            self.overlay_updated.emit()

    def _on_channel_changed(self, channel_name):
        if self._overlay:
            self._overlay.set_channel(channel_name if channel_name != "None" else None)
            self.overlay_updated.emit()

    def _on_toggle(self):
        self._collapsed = not self._collapsed
        if self._collapsed:
            self.setFixedWidth(40)
            self._toggle_button.setText(">>")
            for i in range(self.layout().count() - 1):
                item = self.layout().itemAt(i)
                if item.widget() and item.widget() != self._toggle_button:
                    item.widget().hide()
        else:
            self.setFixedWidth(250)
            self._toggle_button.setText("<< Hide")
            for i in range(self.layout().count() - 1):
                item = self.layout().itemAt(i)
                if item.widget() and item.widget() != self._toggle_button:
                    item.widget().show()

    def set_toggle_visible(self, visible):
        self._toggle_button.setVisible(visible)

    def set_overlay(self, overlay):
        self._overlay = overlay
        if overlay:
            self._enabled_checkbox.setChecked(getattr(overlay, "enabled", True))
            pos = getattr(overlay, "position", (0, 0))
            self._x_slider[1].setValue(int(pos[0] * 100))
            self._y_slider[1].setValue(int(pos[1] * 100))
            self._scale_slider[1].setValue(int(getattr(overlay, "scale", 1.0) * 100))
            self._opacity_slider[1].setValue(
                int(getattr(overlay, "opacity", 1.0) * 100)
            )
            channel = getattr(overlay, "channel", None)
            idx = self._channel_combo.findText(channel if channel else "None")
            if idx >= 0:
                self._channel_combo.setCurrentIndex(idx)

    def set_channels(self, channels):
        current = self._channel_combo.currentText()
        self._channel_combo.clear()
        self._channel_combo.addItem("None")
        for channel in channels:
            self._channel_combo.addItem(channel)
        idx = self._channel_combo.findText(current)
        if idx >= 0:
            self._channel_combo.setCurrentIndex(idx)
