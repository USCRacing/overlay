from PyQt6.QtWidgets import (
    QWidget,
    QVBoxLayout,
    QLabel,
    QSlider,
    QComboBox,
    QCheckBox,
    QFrame,
    QPushButton,
    QLineEdit,
    QColorDialog,
    QHBoxLayout,
    QDoubleSpinBox,
    QSpinBox,
)
from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtGui import QColor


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

        self._position_pixels_label = QLabel("Position: 0 px, 0 px")
        self._position_pixels_label.setStyleSheet("color: #cccccc;")
        layout.addWidget(self._position_pixels_label)

        self._scale_slider = self._create_slider("Scale", 50, 200, 100)
        layout.addLayout(self._scale_slider[0])
        self._scale_slider[1].valueChanged.connect(self._on_scale_changed)

        self._opacity_slider = self._create_slider("Opacity", 0, 100, 100)
        layout.addLayout(self._opacity_slider[0])
        self._opacity_slider[1].valueChanged.connect(self._on_opacity_changed)

        background_label = QLabel("Background")
        background_label.setStyleSheet("margin-top: 8px; font-weight: bold;")
        layout.addWidget(background_label)

        self._bg_override_checkbox = QCheckBox("Override background for this overlay")
        self._bg_override_checkbox.stateChanged.connect(self._on_bg_override_changed)
        layout.addWidget(self._bg_override_checkbox)

        bg_row = QHBoxLayout()
        self._bg_color_button = QPushButton("Pick Background Color")
        self._bg_color_button.clicked.connect(self._on_bg_color_clicked)
        bg_row.addWidget(self._bg_color_button)
        layout.addLayout(bg_row)

        self._bg_opacity_slider = self._create_slider("Background Opacity", 0, 100, 35)
        layout.addLayout(self._bg_opacity_slider[0])
        self._bg_opacity_slider[1].valueChanged.connect(self._on_bg_opacity_changed)

        self._channel_label = QLabel("Channel")
        self._channel_label.setStyleSheet("margin-top: 8px;")
        layout.addWidget(self._channel_label)

        self._channel_combo = QComboBox()
        self._channel_combo.addItem("None")
        self._channel_combo.currentTextChanged.connect(self._on_channel_changed)
        layout.addWidget(self._channel_combo)

        self._channel_x_label = QLabel("X Channel")
        self._channel_x_label.setStyleSheet("margin-top: 4px;")
        layout.addWidget(self._channel_x_label)
        self._channel_x_combo = QComboBox()
        self._channel_x_combo.addItem("None")
        self._channel_x_combo.currentTextChanged.connect(self._on_channel_x_changed)
        layout.addWidget(self._channel_x_combo)

        self._channel_y_label = QLabel("Y Channel")
        self._channel_y_label.setStyleSheet("margin-top: 4px;")
        layout.addWidget(self._channel_y_label)
        self._channel_y_combo = QComboBox()
        self._channel_y_combo.addItem("None")
        self._channel_y_combo.currentTextChanged.connect(self._on_channel_y_changed)
        layout.addWidget(self._channel_y_combo)

        self._channel_x_label.hide()
        self._channel_x_combo.hide()
        self._channel_y_label.hide()
        self._channel_y_combo.hide()

        self._text_section = QFrame()
        text_layout = QVBoxLayout(self._text_section)
        text_layout.setContentsMargins(0, 0, 0, 0)
        text_label = QLabel("Text Overlay")
        text_label.setStyleSheet("font-weight: bold;")
        text_layout.addWidget(text_label)
        self._text_format_input = QLineEdit()
        self._text_format_input.setPlaceholderText(
            "Format, e.g. OIL TEMP: {value:.1f} C"
        )
        self._text_format_input.textChanged.connect(self._on_text_format_changed)
        text_layout.addWidget(self._text_format_input)
        self._text_size_slider = self._create_slider("Font Size", 8, 48, 18, "px")
        text_layout.addLayout(self._text_size_slider[0])
        self._text_size_slider[1].valueChanged.connect(self._on_text_size_changed)
        self._text_color_button = QPushButton("Pick Text Color")
        self._text_color_button.clicked.connect(self._on_text_color_clicked)
        text_layout.addWidget(self._text_color_button)
        layout.addWidget(self._text_section)
        self._text_section.hide()

        self._bar_section = QFrame()
        bar_layout = QVBoxLayout(self._bar_section)
        bar_layout.setContentsMargins(0, 0, 0, 0)
        bar_label = QLabel("Bar Overlay")
        bar_label.setStyleSheet("font-weight: bold;")
        bar_layout.addWidget(bar_label)
        self._bar_orientation_combo = QComboBox()
        self._bar_orientation_combo.addItems(["vertical", "horizontal"])
        self._bar_orientation_combo.currentTextChanged.connect(
            self._on_bar_orientation_changed
        )
        bar_layout.addWidget(self._bar_orientation_combo)
        size_row = QHBoxLayout()
        self._bar_width_spin = QSpinBox()
        self._bar_width_spin.setRange(40, 800)
        self._bar_width_spin.valueChanged.connect(self._on_bar_size_changed)
        self._bar_height_spin = QSpinBox()
        self._bar_height_spin.setRange(30, 600)
        self._bar_height_spin.valueChanged.connect(self._on_bar_size_changed)
        size_row.addWidget(QLabel("Width"))
        size_row.addWidget(self._bar_width_spin)
        size_row.addWidget(QLabel("Height"))
        size_row.addWidget(self._bar_height_spin)
        bar_layout.addLayout(size_row)
        bar_range_row = QHBoxLayout()
        self._bar_min_spin = QDoubleSpinBox()
        self._bar_min_spin.setRange(-100000, 100000)
        self._bar_min_spin.setDecimals(2)
        self._bar_min_spin.valueChanged.connect(self._on_bar_range_changed)
        self._bar_max_spin = QDoubleSpinBox()
        self._bar_max_spin.setRange(-100000, 100000)
        self._bar_max_spin.setDecimals(2)
        self._bar_max_spin.valueChanged.connect(self._on_bar_range_changed)
        bar_range_row.addWidget(QLabel("Min"))
        bar_range_row.addWidget(self._bar_min_spin)
        bar_range_row.addWidget(QLabel("Max"))
        bar_range_row.addWidget(self._bar_max_spin)
        bar_layout.addLayout(bar_range_row)
        self._bar_label_input = QLineEdit()
        self._bar_label_input.setPlaceholderText("Label")
        self._bar_label_input.textChanged.connect(self._on_bar_label_changed)
        bar_layout.addWidget(self._bar_label_input)
        self._bar_value_format_input = QLineEdit()
        self._bar_value_format_input.setPlaceholderText(
            "Value format, e.g. {value:.0f}%"
        )
        self._bar_value_format_input.textChanged.connect(
            self._on_bar_value_format_changed
        )
        bar_layout.addWidget(self._bar_value_format_input)
        self._bar_show_value_checkbox = QCheckBox("Show value")
        self._bar_show_value_checkbox.stateChanged.connect(
            self._on_bar_show_value_changed
        )
        bar_layout.addWidget(self._bar_show_value_checkbox)
        self._bar_color_button = QPushButton("Pick Bar Color")
        self._bar_color_button.clicked.connect(self._on_bar_color_clicked)
        bar_layout.addWidget(self._bar_color_button)
        layout.addWidget(self._bar_section)
        self._bar_section.hide()

        self._gg_section = QFrame()
        gg_layout = QVBoxLayout(self._gg_section)
        gg_layout.setContentsMargins(0, 0, 0, 0)
        gg_label = QLabel("G-G Overlay")
        gg_label.setStyleSheet("font-weight: bold;")
        gg_layout.addWidget(gg_label)
        self._gg_max_slider = self._create_slider("Max G", 5, 50, 20)
        gg_layout.addLayout(self._gg_max_slider[0])
        self._gg_max_slider[2].setText("Max G: 2.0")
        self._gg_max_slider[1].valueChanged.connect(self._on_gg_max_changed)
        self._gg_axis_checkbox = QCheckBox("Show axis labels")
        self._gg_axis_checkbox.stateChanged.connect(self._on_gg_axis_visibility_changed)
        gg_layout.addWidget(self._gg_axis_checkbox)
        self._gg_x_title_input = QLineEdit()
        self._gg_x_title_input.setPlaceholderText("X axis title")
        self._gg_x_title_input.textChanged.connect(self._on_gg_titles_changed)
        gg_layout.addWidget(self._gg_x_title_input)
        self._gg_y_title_input = QLineEdit()
        self._gg_y_title_input.setPlaceholderText("Y axis title")
        self._gg_y_title_input.textChanged.connect(self._on_gg_titles_changed)
        gg_layout.addWidget(self._gg_y_title_input)
        layout.addWidget(self._gg_section)
        self._gg_section.hide()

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

    def _create_slider(self, label_text, min_val, max_val, default_val, suffix="%"):
        container = QVBoxLayout()
        label = QLabel(f"{label_text}: {default_val}{suffix}")
        container.addWidget(label)

        slider = QSlider(Qt.Orientation.Horizontal)
        slider.setRange(min_val, max_val)
        slider.setValue(default_val)
        slider.valueChanged.connect(
            lambda v: label.setText(f"{label_text}: {v}{suffix}")
        )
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
            self._update_position_pixels()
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

    def _on_channel_x_changed(self, channel_name):
        if self._overlay:
            self._overlay.set_channel_x(
                channel_name if channel_name != "None" else None
            )
            self.overlay_updated.emit()

    def _on_channel_y_changed(self, channel_name):
        if self._overlay:
            self._overlay.set_channel_y(
                channel_name if channel_name != "None" else None
            )
            self.overlay_updated.emit()

    def _on_bg_override_changed(self, state):
        if self._overlay:
            self._overlay.set_background_override(state == Qt.CheckState.Checked.value)
            self._bg_opacity_slider[1].setValue(
                int(self._overlay.background_opacity * 100)
            )
            self._update_color_button(
                self._bg_color_button, self._overlay.background_color
            )
            self.overlay_updated.emit()

    def _on_bg_color_clicked(self):
        if not self._overlay:
            return
        current = self._overlay.background_color
        color = QColorDialog.getColor(current, self, "Select Background Color")
        if color.isValid():
            self._overlay.set_background_color(color)
            self._update_color_button(self._bg_color_button, color)
            self.overlay_updated.emit()

    def _on_bg_opacity_changed(self, value):
        if self._overlay:
            self._overlay.set_background_opacity(value / 100.0)
            self.overlay_updated.emit()

    def _on_text_format_changed(self, text):
        if self._overlay:
            self._overlay.set_text_format(text)
            self.overlay_updated.emit()

    def _on_text_size_changed(self, value):
        if self._overlay:
            self._overlay.set_text_size(value)
            self.overlay_updated.emit()

    def _on_text_color_clicked(self):
        if not self._overlay:
            return
        color = QColorDialog.getColor(
            self._overlay.text_color, self, "Select Text Color"
        )
        if color.isValid():
            self._overlay.set_text_color(color)
            self._update_color_button(self._text_color_button, color)
            self.overlay_updated.emit()

    def _on_bar_orientation_changed(self, orientation):
        if self._overlay:
            self._overlay.set_bar_orientation(orientation)
            self._bar_width_spin.setValue(getattr(self._overlay, "bar_width", 90))
            self._bar_height_spin.setValue(getattr(self._overlay, "bar_height", 110))
            self.overlay_updated.emit()

    def _on_bar_range_changed(self, _value):
        if self._overlay:
            self._overlay.set_bar_range(
                self._bar_min_spin.value(), self._bar_max_spin.value()
            )
            self.overlay_updated.emit()

    def _on_bar_label_changed(self, text):
        if self._overlay:
            self._overlay.set_bar_label(text)
            self.overlay_updated.emit()

    def _on_bar_size_changed(self, _value):
        if self._overlay:
            self._overlay.set_bar_size(
                self._bar_width_spin.value(), self._bar_height_spin.value()
            )
            self.overlay_updated.emit()

    def _on_bar_value_format_changed(self, text):
        if self._overlay:
            self._overlay.set_bar_value_format(text)
            self.overlay_updated.emit()

    def _on_bar_show_value_changed(self, state):
        if self._overlay:
            self._overlay.set_bar_show_value(state == Qt.CheckState.Checked.value)
            self.overlay_updated.emit()

    def _on_bar_color_clicked(self):
        if not self._overlay:
            return
        color = QColorDialog.getColor(self._overlay.bar_color, self, "Select Bar Color")
        if color.isValid():
            self._overlay.set_bar_color(color)
            self._update_color_button(self._bar_color_button, color)
            self.overlay_updated.emit()

    def _on_gg_max_changed(self, value):
        if self._overlay:
            max_g = value / 10.0
            self._overlay.set_gg_max(max_g)
            self._gg_max_slider[2].setText(f"Max G: {max_g:.1f}")
            self.overlay_updated.emit()

    def _on_gg_axis_visibility_changed(self, state):
        if self._overlay:
            self._overlay.set_gg_axis_visibility(state == Qt.CheckState.Checked.value)
            self.overlay_updated.emit()

    def _on_gg_titles_changed(self):
        if self._overlay:
            self._overlay.set_gg_titles(
                self._gg_x_title_input.text(), self._gg_y_title_input.text()
            )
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
            self._update_position_pixels()

            self._bg_override_checkbox.setChecked(
                getattr(overlay, "background_override", False)
            )
            bg_color = getattr(overlay, "background_color", QColor("#ffffff"))
            self._update_color_button(self._bg_color_button, bg_color)
            self._bg_opacity_slider[1].setValue(
                int(getattr(overlay, "background_opacity", 0.35) * 100)
            )

            overlay_type = getattr(overlay, "overlay_type", "")
            self._text_section.setVisible(overlay_type == "text")
            self._bar_section.setVisible(overlay_type == "bar")
            self._gg_section.setVisible(overlay_type == "gg")

            if overlay_type == "gg":
                self._channel_combo.hide()
                self._channel_label.hide()
                self._channel_x_label.show()
                self._channel_x_combo.show()
                self._channel_y_label.show()
                self._channel_y_combo.show()
            else:
                self._channel_combo.show()
                self._channel_label.show()
                self._channel_x_label.hide()
                self._channel_x_combo.hide()
                self._channel_y_label.hide()
                self._channel_y_combo.hide()

            channel = getattr(overlay, "channel", None)
            idx = self._channel_combo.findText(channel if channel else "None")
            if idx >= 0:
                self._channel_combo.setCurrentIndex(idx)

            channel_x = getattr(overlay, "channel_x", None)
            idx_x = self._channel_x_combo.findText(channel_x if channel_x else "None")
            if idx_x >= 0:
                self._channel_x_combo.setCurrentIndex(idx_x)

            channel_y = getattr(overlay, "channel_y", None)
            idx_y = self._channel_y_combo.findText(channel_y if channel_y else "None")
            if idx_y >= 0:
                self._channel_y_combo.setCurrentIndex(idx_y)

            if overlay_type == "text":
                self._text_format_input.setText(
                    getattr(overlay, "text_format", "{value}")
                )
                self._text_size_slider[1].setValue(getattr(overlay, "text_size", 18))
                self._update_color_button(
                    self._text_color_button,
                    getattr(overlay, "text_color", QColor("#ffffff")),
                )

            if overlay_type == "bar":
                self._bar_orientation_combo.setCurrentText(
                    getattr(overlay, "bar_orientation", "vertical")
                )
                self._bar_width_spin.setValue(getattr(overlay, "bar_width", 90))
                self._bar_height_spin.setValue(getattr(overlay, "bar_height", 110))
                self._bar_min_spin.setValue(getattr(overlay, "bar_min", 0.0))
                self._bar_max_spin.setValue(getattr(overlay, "bar_max", 100.0))
                self._bar_label_input.setText(getattr(overlay, "bar_label", ""))
                self._bar_value_format_input.setText(
                    getattr(overlay, "bar_value_format", "{value:.0f}%")
                )
                self._bar_show_value_checkbox.setChecked(
                    getattr(overlay, "bar_show_value", True)
                )
                self._update_color_button(
                    self._bar_color_button,
                    getattr(overlay, "bar_color", QColor("#2ecc71")),
                )

            if overlay_type == "gg":
                gg_max = getattr(overlay, "gg_max", 2.0)
                self._gg_max_slider[1].setValue(int(gg_max * 10))
                self._gg_max_slider[2].setText(f"Max G: {gg_max:.1f}")
                self._gg_axis_checkbox.setChecked(
                    getattr(overlay, "gg_show_axes", True)
                )
                self._gg_x_title_input.setText(getattr(overlay, "gg_x_title", ""))
                self._gg_y_title_input.setText(getattr(overlay, "gg_y_title", ""))
        else:
            self._text_section.hide()
            self._bar_section.hide()
            self._gg_section.hide()
            self._channel_combo.show()
            self._channel_label.show()
            self._channel_x_label.hide()
            self._channel_x_combo.hide()
            self._channel_y_label.hide()
            self._channel_y_combo.hide()

    def set_channels(self, channels):
        current = self._channel_combo.currentText()
        self._channel_combo.clear()
        self._channel_combo.addItem("None")
        for channel in channels:
            self._channel_combo.addItem(channel)
        idx = self._channel_combo.findText(current)
        if idx >= 0:
            self._channel_combo.setCurrentIndex(idx)

        current_x = self._channel_x_combo.currentText()
        self._channel_x_combo.clear()
        self._channel_x_combo.addItem("None")
        for channel in channels:
            self._channel_x_combo.addItem(channel)
        idx_x = self._channel_x_combo.findText(current_x)
        if idx_x >= 0:
            self._channel_x_combo.setCurrentIndex(idx_x)

        current_y = self._channel_y_combo.currentText()
        self._channel_y_combo.clear()
        self._channel_y_combo.addItem("None")
        for channel in channels:
            self._channel_y_combo.addItem(channel)
        idx_y = self._channel_y_combo.findText(current_y)
        if idx_y >= 0:
            self._channel_y_combo.setCurrentIndex(idx_y)

    def _update_position_pixels(self):
        if not self._overlay:
            return
        pos = getattr(self._overlay, "position_pixels", None)
        if pos:
            self._position_pixels_label.setText(
                f"Position: {int(pos[0])} px, {int(pos[1])} px"
            )

    def refresh_position(self):
        self._update_position_pixels()

    def _update_color_button(self, button, color):
        text_color = "#000000" if color.lightness() > 180 else "#ffffff"
        button.setStyleSheet(f"background-color: {color.name()}; color: {text_color};")
