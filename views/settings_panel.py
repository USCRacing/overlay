from PyQt6.QtWidgets import (
    QWidget,
    QVBoxLayout,
    QLabel,
    QComboBox,
    QCheckBox,
    QFrame,
    QPushButton,
    QLineEdit,
    QColorDialog,
    QFileDialog,
    QHBoxLayout,
    QScrollArea,
)
from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtGui import QColor
import qtawesome as qta
import utils.theme as T
from utils.overlay_validation import (
    OverlayValidationError,
    validate_gg_transform,
    validate_value_format,
)
from widgets.channel_selector import (
    NoWheelDoubleSpinBox,
    NoWheelSlider,
    NoWheelSpinBox,
    attach_channel_completer,
)


class SettingsPanel(QWidget):
    overlay_updated = pyqtSignal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self._overlay = None
        self._updating_ui = False
        self._setup_ui()
        self.setMinimumWidth(260)

    # ---------------------------------------------------------------- Helpers
    @staticmethod
    def _section_label(text: str) -> QLabel:
        lbl = QLabel(text.upper())
        lbl.setStyleSheet(
            f"color: {T.TEXT_MUTED}; font-size: 10px; font-weight: 600;"
            f" letter-spacing: 0.8px; padding: 0; margin: 0; background: transparent;"
        )
        return lbl

    @staticmethod
    def _divider() -> QFrame:
        line = QFrame()
        line.setFrameShape(QFrame.Shape.HLine)
        line.setFixedHeight(1)
        line.setStyleSheet(f"background: {T.BORDER_SUBTLE}; border: none;")
        return line

    @staticmethod
    def _set_layout_visible(layout, visible):
        for i in range(layout.count()):
            item = layout.itemAt(i)
            widget = item.widget()
            child_layout = item.layout()
            if widget is not None:
                widget.setVisible(visible)
            if child_layout is not None:
                SettingsPanel._set_layout_visible(child_layout, visible)

    @staticmethod
    def _set_button_icon(button, icon_name):
        try:
            button.setIcon(qta.icon(icon_name, color=T.TEXT_SECONDARY, color_active=T.TEXT_PRIMARY))
        except Exception:
            pass

    @staticmethod
    def _icon_label(text, icon_name=None):
        wrapper = QWidget()
        wrapper.setStyleSheet("background: transparent; border: none;")
        layout = QHBoxLayout(wrapper)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(4)
        if icon_name:
            icon_label = QLabel()
            icon_label.setStyleSheet("background: transparent; border: none;")
            try:
                icon_label.setPixmap(qta.icon(icon_name, color=T.TEXT_SECONDARY).pixmap(11, 11))
                layout.addWidget(icon_label)
            except Exception:
                pass
        text_label = QLabel(text)
        text_label.setStyleSheet(f"color: {T.TEXT_SECONDARY}; font-size: 11px;")
        layout.addWidget(text_label)
        return wrapper

    @staticmethod
    def _row_label(text):
        label = QLabel(text)
        label.setStyleSheet(f"color: {T.TEXT_SECONDARY}; font-size: 11px;")
        return label

    @staticmethod
    def _validation_label():
        label = QLabel("")
        label.setWordWrap(True)
        label.setStyleSheet(f"color: {T.ERROR}; font-size: 10px; background: transparent;")
        label.hide()
        return label

    @staticmethod
    def _set_validation_feedback(line_edit, label, message=""):
        if message:
            line_edit.setStyleSheet(
                f"QLineEdit {{ background-color: {T.BG_INPUT};"
                f" border: 1px solid {T.ERROR}; border-radius: {T.RADIUS_SM}px;"
                f" padding: 4px 8px; color: {T.TEXT_PRIMARY};"
                f" selection-background-color: {T.ACCENT_MUTED};"
                f" selection-color: {T.TEXT_PRIMARY}; min-height: {T.CONTROL_HEIGHT_SM}px; }}"
                f"QLineEdit:focus {{ border-color: {T.ERROR}; }}"
            )
            line_edit.setToolTip(message)
            label.setText(message)
            label.show()
            return

        line_edit.setStyleSheet("")
        line_edit.setToolTip("")
        label.clear()
        label.hide()

    def _make_color_button(self, text, clicked_slot):
        button = QPushButton(text)
        button.setFixedHeight(T.CONTROL_HEIGHT_SM)
        self._set_button_icon(button, "fa5s.palette")
        button.clicked.connect(clicked_slot)
        return button

    def _make_spin_box(
        self,
        spin_cls,
        min_value,
        max_value,
        *,
        decimals=None,
        single_step=None,
        suffix="",
        prefix="",
        width=None,
        min_width=None,
        max_width=None,
        value_changed=None,
    ):
        spin = spin_cls()
        spin.setRange(min_value, max_value)
        if decimals is not None and hasattr(spin, "setDecimals"):
            spin.setDecimals(decimals)
        if single_step is not None:
            spin.setSingleStep(single_step)
        if suffix:
            spin.setSuffix(suffix)
        if prefix:
            spin.setPrefix(prefix)
        spin.setFixedHeight(T.CONTROL_HEIGHT_SM)
        if width is not None:
            spin.setFixedWidth(width)
        else:
            if min_width is not None:
                spin.setMinimumWidth(min_width)
            if max_width is not None:
                spin.setMaximumWidth(max_width)
        if value_changed is not None:
            spin.valueChanged.connect(value_changed)
        return spin

    def _make_range_row(
        self,
        min_label,
        max_label,
        *,
        min_icon=None,
        max_icon=None,
        spin_cls=NoWheelDoubleSpinBox,
        min_range=(0, 100),
        max_range=None,
        decimals=None,
        single_step=None,
        min_single_step=None,
        max_single_step=None,
        suffix="",
        spin_width=None,
        value_changed=None,
    ):
        max_range = max_range or min_range
        min_step = single_step if min_single_step is None else min_single_step
        max_step = single_step if max_single_step is None else max_single_step
        row = QHBoxLayout()
        min_spin = self._make_spin_box(
            spin_cls,
            min_range[0],
            min_range[1],
            decimals=decimals,
            single_step=min_step,
            suffix=suffix,
            width=spin_width,
            value_changed=value_changed,
        )
        max_spin = self._make_spin_box(
            spin_cls,
            max_range[0],
            max_range[1],
            decimals=decimals,
            single_step=max_step,
            suffix=suffix,
            width=spin_width,
            value_changed=value_changed,
        )
        min_label_widget = (
            self._icon_label(min_label, min_icon) if min_icon else self._row_label(min_label)
        )
        max_label_widget = (
            self._icon_label(max_label, max_icon) if max_icon else self._row_label(max_label)
        )
        row.addWidget(min_label_widget)
        row.addWidget(min_spin)
        row.addWidget(max_label_widget)
        row.addWidget(max_spin)
        return row, min_spin, max_spin

    def _setup_ui(self):
        # Outer: scroll area so panel doesn't get squashed
        scroll = QScrollArea(self)
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        scroll.setStyleSheet("background: transparent; border: none;")

        outer_layout = QVBoxLayout(self)
        outer_layout.setContentsMargins(0, 0, 0, 0)
        outer_layout.setSpacing(0)
        outer_layout.addWidget(scroll)

        container = QWidget()
        container.setStyleSheet("background: transparent;")
        layout = QVBoxLayout(container)
        layout.setContentsMargins(14, 14, 14, 14)
        layout.setSpacing(10)
        scroll.setWidget(container)

        # ---- General section ----------------------------------------
        layout.addWidget(self._section_label("General"))

        self._enabled_checkbox = QCheckBox("Enabled")
        self._enabled_checkbox.setChecked(True)
        self._enabled_checkbox.stateChanged.connect(self._on_enabled_changed)
        layout.addWidget(self._enabled_checkbox)

        self._x_slider = self._create_slider(
            "X Position",
            0,
            1000,
            0,
            suffix="",
            value_formatter=lambda value: f"{value / 10:.1f}%",
        )
        layout.addLayout(self._x_slider[0])
        self._x_slider[1].valueChanged.connect(self._on_geometry_slider_changed)

        self._y_slider = self._create_slider(
            "Y Position",
            0,
            1000,
            0,
            suffix="",
            value_formatter=lambda value: f"{value / 10:.1f}%",
        )
        layout.addLayout(self._y_slider[0])
        self._y_slider[1].valueChanged.connect(self._on_geometry_slider_changed)

        self._scale_slider = self._create_slider("Scale", 10, 200, 100)
        layout.addLayout(self._scale_slider[0])
        self._scale_slider[1].valueChanged.connect(self._on_geometry_slider_changed)

        self._geometry_summary_label = QLabel("X 0 px | Y 0 px | 1 x 1 px")
        self._geometry_summary_label.setStyleSheet(
            f"color: {T.TEXT_MUTED}; font-size: 10px; background: transparent;"
        )
        layout.addWidget(self._geometry_summary_label)

        self._geometry_more_button = QPushButton("More")
        self._geometry_more_button.setCheckable(True)
        self._geometry_more_button.setFixedHeight(T.CONTROL_HEIGHT_SM)
        self._set_button_icon(self._geometry_more_button, "fa5s.chevron-down")
        self._geometry_more_button.clicked.connect(self._on_geometry_more_toggled)
        layout.addWidget(self._geometry_more_button)

        self._geometry_more_widget = QWidget()
        self._geometry_more_widget.setStyleSheet("background: transparent;")
        geometry_more_layout = QVBoxLayout(self._geometry_more_widget)
        geometry_more_layout.setContentsMargins(0, 0, 0, 0)
        geometry_more_layout.setSpacing(8)

        position_row, self._x_spin, self._y_spin = self._make_range_row(
            "X",
            "Y",
            spin_cls=NoWheelSpinBox,
            min_range=(0, 100000),
            suffix=" px",
            spin_width=92,
            value_changed=self._on_geometry_changed,
        )
        geometry_more_layout.addLayout(position_row)

        size_row, self._width_spin, self._height_spin = self._make_range_row(
            "W",
            "H",
            spin_cls=NoWheelSpinBox,
            min_range=(1, 100000),
            suffix=" px",
            spin_width=92,
            value_changed=self._on_geometry_changed,
        )
        geometry_more_layout.addLayout(size_row)
        self._geometry_more_widget.hide()
        layout.addWidget(self._geometry_more_widget)

        self._opacity_slider = self._create_slider("Opacity", 0, 100, 100)
        layout.addLayout(self._opacity_slider[0])
        self._opacity_slider[1].valueChanged.connect(self._on_opacity_changed)

        self._background_divider = self._divider()
        layout.addWidget(self._background_divider)

        # ---- Background section -------------------------------------
        self._background_label = self._section_label("Background")
        layout.addWidget(self._background_label)

        self._bg_override_checkbox = QCheckBox("Override for this overlay")
        self._bg_override_checkbox.stateChanged.connect(self._on_bg_override_changed)
        layout.addWidget(self._bg_override_checkbox)

        self._bg_color_button = self._make_color_button(
            "Pick Background Color", self._on_bg_color_clicked
        )
        layout.addWidget(self._bg_color_button)

        self._bg_opacity_slider = self._create_slider("Opacity", 0, 100, 35)
        layout.addLayout(self._bg_opacity_slider[0])
        self._bg_opacity_slider[1].valueChanged.connect(self._on_bg_opacity_changed)
        self._background_widgets = [
            self._background_divider,
            self._background_label,
            self._bg_override_checkbox,
            self._bg_color_button,
        ]

        layout.addWidget(self._divider())

        # ---- Channel section ----------------------------------------
        self._channel_section_label = self._section_label("Data Channel")
        layout.addWidget(self._channel_section_label)

        self._channel_label = QLabel("Channel")
        self._channel_label.setStyleSheet(f"color: {T.TEXT_SECONDARY}; font-size: 11px;")
        layout.addWidget(self._channel_label)

        self._channel_combo = QLineEdit()
        self._channel_combo.setFixedHeight(T.CONTROL_HEIGHT_SM)
        self._channel_combo.setPlaceholderText("Search channels...")
        self._channel_selector = attach_channel_completer(self._channel_combo, include_empty=True)
        self._channel_selector.channel_selected.connect(self._on_channel_changed)
        layout.addWidget(self._channel_combo)

        self._channel_x_label = QLabel("X Channel")
        self._channel_x_label.setStyleSheet(f"color: {T.TEXT_SECONDARY}; font-size: 11px;")
        layout.addWidget(self._channel_x_label)
        self._channel_x_combo = QLineEdit()
        self._channel_x_combo.setFixedHeight(T.CONTROL_HEIGHT_SM)
        self._channel_x_combo.setPlaceholderText("Search channels...")
        self._channel_x_selector = attach_channel_completer(
            self._channel_x_combo, include_empty=True
        )
        self._channel_x_selector.channel_selected.connect(self._on_channel_x_changed)
        layout.addWidget(self._channel_x_combo)

        self._channel_y_label = QLabel("Y Channel")
        self._channel_y_label.setStyleSheet(f"color: {T.TEXT_SECONDARY}; font-size: 11px;")
        layout.addWidget(self._channel_y_label)
        self._channel_y_combo = QLineEdit()
        self._channel_y_combo.setFixedHeight(T.CONTROL_HEIGHT_SM)
        self._channel_y_combo.setPlaceholderText("Search channels...")
        self._channel_y_selector = attach_channel_completer(
            self._channel_y_combo, include_empty=True
        )
        self._channel_y_selector.channel_selected.connect(self._on_channel_y_changed)
        layout.addWidget(self._channel_y_combo)

        self._channel_x_label.hide()
        self._channel_x_combo.hide()
        self._channel_y_label.hide()
        self._channel_y_combo.hide()

        # ---- Text section -------------------------------------------
        self._text_section = QWidget()
        self._text_section.setStyleSheet("background: transparent;")
        text_layout = QVBoxLayout(self._text_section)
        text_layout.setContentsMargins(0, 0, 0, 0)
        text_layout.setSpacing(8)
        text_layout.addWidget(self._divider())
        text_layout.addWidget(self._section_label("Text"))
        self._text_title_input = QLineEdit()
        self._text_title_input.setFixedHeight(T.CONTROL_HEIGHT_SM)
        self._text_title_input.setPlaceholderText("Title (empty uses channel name)")
        self._text_title_input.textChanged.connect(self._on_text_title_changed)
        text_layout.addWidget(self._text_title_input)
        self._text_format_input = QLineEdit()
        self._text_format_input.setFixedHeight(T.CONTROL_HEIGHT_SM)
        self._text_format_input.setPlaceholderText("e.g.  OIL TEMP: {value:.1f} °C")
        self._text_format_input.textChanged.connect(self._on_text_format_changed)
        text_layout.addWidget(self._text_format_input)
        self._text_format_error = self._validation_label()
        text_layout.addWidget(self._text_format_error)
        self._text_size_slider = self._create_slider("Font Size", 8, 48, 18, "px")
        text_layout.addLayout(self._text_size_slider[0])
        self._text_size_slider[1].valueChanged.connect(self._on_text_size_changed)
        self._text_title_size_slider = self._create_slider("Title Font Size", 8, 48, 18, "px")
        text_layout.addLayout(self._text_title_size_slider[0])
        self._text_title_size_slider[1].valueChanged.connect(self._on_text_title_size_changed)
        self._text_color_button = self._make_color_button(
            "Pick Text Color", self._on_text_color_clicked
        )
        text_layout.addWidget(self._text_color_button)
        self._text_show_graph_checkbox = QCheckBox("Show graph")
        self._text_show_graph_checkbox.stateChanged.connect(self._on_text_show_graph_changed)
        text_layout.addWidget(self._text_show_graph_checkbox)
        (
            text_range_row,
            self._text_graph_min_spin,
            self._text_graph_max_spin,
        ) = self._make_range_row(
            "Graph Min",
            "Max",
            min_icon="fa5s.chevron-down",
            max_icon="fa5s.chevron-up",
            min_range=(-1000000, 1000000),
            decimals=3,
            spin_width=84,
            value_changed=self._on_text_graph_range_changed,
        )
        text_layout.addLayout(text_range_row)
        self._text_graph_minor_checkbox = QCheckBox("Show minor horizontal lines")
        self._text_graph_minor_checkbox.stateChanged.connect(self._on_text_graph_minor_changed)
        text_layout.addWidget(self._text_graph_minor_checkbox)
        minor_row = QHBoxLayout()
        minor_label = QLabel("Minor Interval")
        minor_label.setStyleSheet(f"color: {T.TEXT_SECONDARY}; font-size: 11px;")
        self._text_graph_minor_interval_spin = self._make_spin_box(
            NoWheelDoubleSpinBox,
            0.000001,
            1000000,
            decimals=3,
            single_step=1.0,
            width=92,
            value_changed=self._on_text_graph_minor_changed,
        )
        minor_row.addWidget(minor_label)
        minor_row.addStretch()
        minor_row.addWidget(self._text_graph_minor_interval_spin)
        text_layout.addLayout(minor_row)
        self._text_graph_color_button = self._make_color_button(
            "Pick Graph Line Color", self._on_text_graph_color_clicked
        )
        text_layout.addWidget(self._text_graph_color_button)
        layout.addWidget(self._text_section)
        self._text_section.hide()

        # ---- Bar section --------------------------------------------
        self._bar_section = QWidget()
        self._bar_section.setStyleSheet("background: transparent;")
        bar_layout = QVBoxLayout(self._bar_section)
        bar_layout.setContentsMargins(0, 0, 0, 0)
        bar_layout.setSpacing(8)
        bar_layout.addWidget(self._divider())
        bar_layout.addWidget(self._section_label("Bar"))
        self._bar_orientation_combo = QComboBox()
        self._bar_orientation_combo.setFixedHeight(T.CONTROL_HEIGHT_SM)
        self._bar_orientation_combo.addItems(["vertical", "horizontal"])
        self._bar_orientation_combo.currentTextChanged.connect(self._on_bar_orientation_changed)
        bar_layout.addWidget(self._bar_orientation_combo)
        size_row, self._bar_width_spin, self._bar_height_spin = self._make_range_row(
            "W",
            "H",
            min_icon="fa5s.arrow-right",
            max_icon="fa5s.arrow-down",
            spin_cls=NoWheelSpinBox,
            min_range=(40, 800),
            max_range=(30, 600),
            value_changed=self._on_bar_size_changed,
        )
        bar_layout.addLayout(size_row)
        bar_range_row, self._bar_min_spin, self._bar_max_spin = self._make_range_row(
            "Min",
            "Max",
            min_icon="fa5s.chevron-down",
            max_icon="fa5s.chevron-up",
            min_range=(-100000, 100000),
            decimals=2,
            value_changed=self._on_bar_range_changed,
        )
        bar_layout.addLayout(bar_range_row)
        self._bar_label_input = QLineEdit()
        self._bar_label_input.setFixedHeight(T.CONTROL_HEIGHT_SM)
        self._bar_label_input.setPlaceholderText("Label (optional)")
        self._bar_label_input.textChanged.connect(self._on_bar_label_changed)
        bar_layout.addWidget(self._bar_label_input)
        self._bar_value_format_input = QLineEdit()
        self._bar_value_format_input.setFixedHeight(T.CONTROL_HEIGHT_SM)
        self._bar_value_format_input.setPlaceholderText("Value format, e.g. {value:.0f}%")
        self._bar_value_format_input.textChanged.connect(self._on_bar_value_format_changed)
        bar_layout.addWidget(self._bar_value_format_input)
        self._bar_value_format_error = self._validation_label()
        bar_layout.addWidget(self._bar_value_format_error)
        self._bar_show_value_checkbox = QCheckBox("Show value")
        self._bar_show_value_checkbox.stateChanged.connect(self._on_bar_show_value_changed)
        bar_layout.addWidget(self._bar_show_value_checkbox)
        self._bar_color_button = self._make_color_button(
            "Pick Bar Color", self._on_bar_color_clicked
        )
        bar_layout.addWidget(self._bar_color_button)
        layout.addWidget(self._bar_section)
        self._bar_section.hide()

        # ---- Logo section -------------------------------------------
        self._logo_section = QWidget()
        self._logo_section.setStyleSheet("background: transparent;")
        logo_layout = QVBoxLayout(self._logo_section)
        logo_layout.setContentsMargins(0, 0, 0, 0)
        logo_layout.setSpacing(8)
        logo_layout.addWidget(self._divider())
        logo_layout.addWidget(self._section_label("Logo"))

        self._logo_path_label = QLabel("No logo selected")
        self._logo_path_label.setWordWrap(True)
        self._logo_path_label.setStyleSheet(f"color: {T.TEXT_SECONDARY}; font-size: 11px;")
        logo_layout.addWidget(self._logo_path_label)

        self._logo_select_button = QPushButton("Select Logo")
        self._logo_select_button.setFixedHeight(T.CONTROL_HEIGHT_SM)
        self._set_button_icon(self._logo_select_button, "fa5s.image")
        self._logo_select_button.clicked.connect(self._on_logo_select_clicked)
        logo_layout.addWidget(self._logo_select_button)

        logo_size_row, self._logo_width_spin, self._logo_height_spin = self._make_range_row(
            "W",
            "H",
            min_icon="fa5s.arrow-right",
            max_icon="fa5s.arrow-down",
            spin_cls=NoWheelSpinBox,
            min_range=(40, 1000),
            max_range=(30, 800),
            value_changed=self._on_logo_size_changed,
        )
        logo_layout.addLayout(logo_size_row)

        layout.addWidget(self._logo_section)
        self._logo_section.hide()

        # ---- Input HUD section --------------------------------------
        self._input_hud_section = QWidget()
        self._input_hud_section.setStyleSheet("background: transparent;")
        input_hud_layout = QVBoxLayout(self._input_hud_section)
        input_hud_layout.setContentsMargins(0, 0, 0, 0)
        input_hud_layout.setSpacing(8)
        input_hud_layout.addWidget(self._divider())
        input_hud_layout.addWidget(self._section_label("Input HUD"))

        steering_range_row = QHBoxLayout()
        steering_range_label = QLabel("Steering Range")
        steering_range_label.setStyleSheet(f"color: {T.TEXT_SECONDARY}; font-size: 11px;")
        self._input_hud_steering_range_spin = self._make_spin_box(
            NoWheelDoubleSpinBox,
            1.0,
            1800.0,
            decimals=0,
            single_step=10.0,
            suffix=" deg",
            value_changed=self._on_input_hud_steering_range_changed,
        )
        steering_range_row.addWidget(steering_range_label)
        steering_range_row.addStretch()
        steering_range_row.addWidget(self._input_hud_steering_range_spin)
        input_hud_layout.addLayout(steering_range_row)

        layout.addWidget(self._input_hud_section)
        self._input_hud_section.hide()

        # ---- GG section ---------------------------------------------
        self._gg_section = QWidget()
        self._gg_section.setStyleSheet("background: transparent;")
        gg_layout = QVBoxLayout(self._gg_section)
        gg_layout.setContentsMargins(0, 0, 0, 0)
        gg_layout.setSpacing(8)
        gg_layout.addWidget(self._divider())
        gg_layout.addWidget(self._section_label("G-G Diagram"))
        self._gg_max_slider = self._create_slider(
            "G Scale", 5, 50, 20, value_formatter=lambda v: f"{v / 10.0:.1f} g"
        )
        gg_layout.addLayout(self._gg_max_slider[0])
        self._gg_max_slider[2].setText("G Scale: 2.0")
        self._gg_max_slider[1].valueChanged.connect(self._on_gg_max_changed)
        gg_tail_row = QHBoxLayout()
        gg_tail_label = QLabel("Tail Duration")
        gg_tail_label.setStyleSheet(f"color: {T.TEXT_SECONDARY}; font-size: 11px;")
        self._gg_tail_spin = self._make_spin_box(
            NoWheelDoubleSpinBox,
            0.0,
            15.0,
            decimals=1,
            single_step=0.5,
            suffix=" s",
            value_changed=self._on_gg_tail_changed,
        )
        gg_tail_row.addWidget(gg_tail_label)
        gg_tail_row.addStretch()
        gg_tail_row.addWidget(self._gg_tail_spin)
        gg_layout.addLayout(gg_tail_row)

        gg_tick_row, self._gg_major_tick_spin, self._gg_minor_tick_spin = (
            self._make_range_row(
                "Major",
                "Minor",
                min_range=(0.1, 5.0),
                decimals=1,
                single_step=0.1,
                suffix=" g",
                value_changed=self._on_gg_ticks_changed,
            )
        )
        gg_layout.addLayout(gg_tick_row)

        self._gg_x_transform_input = QLineEdit()
        self._gg_x_transform_input.setFixedHeight(T.CONTROL_HEIGHT_SM)
        self._gg_x_transform_input.setPlaceholderText("X math, e.g. x - 0.12")
        self._gg_x_transform_input.textChanged.connect(self._on_gg_transforms_changed)
        gg_layout.addWidget(self._gg_x_transform_input)
        self._gg_x_transform_error = self._validation_label()
        gg_layout.addWidget(self._gg_x_transform_error)

        self._gg_y_transform_input = QLineEdit()
        self._gg_y_transform_input.setFixedHeight(T.CONTROL_HEIGHT_SM)
        self._gg_y_transform_input.setPlaceholderText("Y math, e.g. x + 0.08")
        self._gg_y_transform_input.textChanged.connect(self._on_gg_transforms_changed)
        gg_layout.addWidget(self._gg_y_transform_input)
        self._gg_y_transform_error = self._validation_label()
        gg_layout.addWidget(self._gg_y_transform_error)

        self._gg_axis_checkbox = QCheckBox("Show axis labels")
        self._gg_axis_checkbox.stateChanged.connect(self._on_gg_axis_visibility_changed)
        gg_layout.addWidget(self._gg_axis_checkbox)
        self._gg_x_title_input = QLineEdit()
        self._gg_x_title_input.setFixedHeight(T.CONTROL_HEIGHT_SM)
        self._gg_x_title_input.setPlaceholderText("X axis title")
        self._gg_x_title_input.textChanged.connect(self._on_gg_titles_changed)
        gg_layout.addWidget(self._gg_x_title_input)
        self._gg_y_title_input = QLineEdit()
        self._gg_y_title_input.setFixedHeight(T.CONTROL_HEIGHT_SM)
        self._gg_y_title_input.setPlaceholderText("Y axis title")
        self._gg_y_title_input.textChanged.connect(self._on_gg_titles_changed)
        gg_layout.addWidget(self._gg_y_title_input)
        layout.addWidget(self._gg_section)
        self._gg_section.hide()

        # ---- GPS section --------------------------------------------
        self._gps_section = QWidget()
        self._gps_section.setStyleSheet("background: transparent;")
        gps_layout = QVBoxLayout(self._gps_section)
        gps_layout.setContentsMargins(0, 0, 0, 0)
        gps_layout.setSpacing(8)
        gps_layout.addWidget(self._divider())
        gps_layout.addWidget(self._section_label("GPS Track"))

        gps_window_row, self._gps_before_spin, self._gps_after_spin = self._make_range_row(
            "Before",
            "After",
            min_range=(0.0, 120.0),
            decimals=1,
            single_step=0.5,
            suffix=" s",
            value_changed=self._on_gps_window_changed,
        )
        gps_layout.addLayout(gps_window_row)

        self._gps_arrow_slider = self._create_slider("Arrow Size", 35, 140, 70)
        gps_layout.addLayout(self._gps_arrow_slider[0])
        self._gps_arrow_slider[1].valueChanged.connect(self._on_gps_arrow_changed)

        self._gps_speedometer_slider = self._create_slider("Speedometer Size", 60, 160, 100)
        gps_layout.addLayout(self._gps_speedometer_slider[0])
        self._gps_speedometer_slider[1].valueChanged.connect(self._on_gps_speedometer_size_changed)

        self._gps_speed_label_input = QLineEdit()
        self._gps_speed_label_input.setFixedHeight(T.CONTROL_HEIGHT_SM)
        self._gps_speed_label_input.setPlaceholderText("Speed label")
        self._gps_speed_label_input.textChanged.connect(self._on_gps_speed_label_changed)
        gps_layout.addWidget(self._gps_speed_label_input)

        layout.addWidget(self._gps_section)
        self._gps_section.hide()

        # ---- Gauge section ---------------------------------
        self._gauge_section = QWidget()
        self._gauge_section.setStyleSheet("background: transparent;")
        gauge_layout = QVBoxLayout(self._gauge_section)
        gauge_layout.setContentsMargins(0, 0, 0, 0)
        gauge_layout.setSpacing(8)
        gauge_layout.addWidget(self._divider())
        gauge_layout.addWidget(self._section_label("Gauge Overlay"))

        self._gauge_speed_unit_input = QLineEdit()
        self._gauge_speed_unit_input.setFixedHeight(T.CONTROL_HEIGHT_SM)
        self._gauge_speed_unit_input.setPlaceholderText("Speed unit")
        self._gauge_speed_unit_input.textChanged.connect(self._on_gauge_text_changed)
        gauge_layout.addWidget(self._gauge_speed_unit_input)

        self._gauge_rpm_label_input = QLineEdit()
        self._gauge_rpm_label_input.setFixedHeight(T.CONTROL_HEIGHT_SM)
        self._gauge_rpm_label_input.setPlaceholderText("RPM label")
        self._gauge_rpm_label_input.textChanged.connect(self._on_gauge_text_changed)
        gauge_layout.addWidget(self._gauge_rpm_label_input)

        (
            gauge_range_row,
            self._gauge_min_rpm_spin,
            self._gauge_max_rpm_spin,
        ) = self._make_range_row(
            "Gauge Min",
            "Max",
            min_icon="fa5s.chevron-down",
            max_icon="fa5s.chevron-up",
            spin_cls=NoWheelSpinBox,
            min_range=(0, 30000),
            max_range=(100, 30000),
            single_step=100,
            value_changed=self._on_gauge_rpm_range_changed,
        )
        gauge_layout.addLayout(gauge_range_row)

        tick_row, self._gauge_minor_tick_spin, self._gauge_major_tick_spin = (
            self._make_range_row(
                "Minor",
                "Major",
                min_icon="fa5s.chevron-down",
                max_icon="fa5s.chevron-up",
                spin_cls=NoWheelSpinBox,
                min_range=(1, 10000),
                max_range=(1, 30000),
                min_single_step=50,
                max_single_step=100,
                value_changed=self._on_gauge_tick_steps_changed,
            )
        )
        gauge_layout.addLayout(tick_row)

        self._gauge_label_divisor_spin = self._make_spin_box(
            NoWheelSpinBox,
            1,
            100000,
            single_step=100,
            prefix="Label Divisor ",
            value_changed=self._on_gauge_label_divisor_changed,
        )
        gauge_layout.addWidget(self._gauge_label_divisor_spin)

        self._gauge_shift_checkbox = QCheckBox("Show shift lights")
        self._gauge_shift_checkbox.stateChanged.connect(self._on_gauge_shift_enabled_changed)
        gauge_layout.addWidget(self._gauge_shift_checkbox)

        shift_range_row, self._gauge_shift_start_spin, self._gauge_shift_end_spin = (
            self._make_range_row(
                "Start",
                "End",
                spin_cls=NoWheelSpinBox,
                min_range=(0, 30000),
                single_step=100,
                value_changed=self._on_gauge_shift_range_changed,
            )
        )
        gauge_layout.addLayout(shift_range_row)

        self._gauge_shift_yellow_button = self._make_color_button(
            "Pick Yellow Color", lambda: self._on_gauge_shift_color_clicked("yellow")
        )
        gauge_layout.addWidget(self._gauge_shift_yellow_button)

        self._gauge_shift_orange_button = self._make_color_button(
            "Pick Orange Color", lambda: self._on_gauge_shift_color_clicked("orange")
        )
        gauge_layout.addWidget(self._gauge_shift_orange_button)

        self._gauge_shift_red_button = self._make_color_button(
            "Pick Red Color", lambda: self._on_gauge_shift_color_clicked("red")
        )
        gauge_layout.addWidget(self._gauge_shift_red_button)

        layout.addWidget(self._gauge_section)
        self._gauge_section.hide()

        layout.addStretch()

        self._toggle_button = QPushButton("Hide")
        self._set_button_icon(self._toggle_button, "fa5s.chevron-left")
        self._toggle_button.setStyleSheet(
            f"QPushButton {{ background-color: {T.BG_HOVER}; border: none; padding: 8px;"
            f" border-radius: {T.RADIUS_SM}px; color: {T.TEXT_SECONDARY}; }}"
            f"QPushButton:hover {{ color: {T.TEXT_PRIMARY}; }}"
        )
        self._toggle_button.clicked.connect(self._on_toggle)
        layout.addWidget(self._toggle_button)

        self._collapsed = False

    def _create_slider(
        self, label_text, min_val, max_val, default_val, suffix="%", value_formatter=None
    ):
        container = QVBoxLayout()
        container.setSpacing(3)
        format_value = value_formatter or (lambda v: f"{v}{suffix}")

        header_row = QHBoxLayout()
        lbl_name = QLabel(label_text)
        lbl_name.setStyleSheet(f"color: {T.TEXT_SECONDARY}; font-size: 11px;")
        lbl_val = QLabel(format_value(default_val))
        lbl_val.setStyleSheet(f"color: {T.TEXT_PRIMARY}; font-size: 11px; font-weight: 600;")
        header_row.addWidget(lbl_name)
        header_row.addStretch()
        header_row.addWidget(lbl_val)
        container.addLayout(header_row)

        # Combined label that tracks value (referenced externally as tuple[2])
        label = QLabel(f"{label_text}: {format_value(default_val)}")
        label.hide()  # hidden — kept for backward-compat references only

        slider = NoWheelSlider(Qt.Orientation.Horizontal)
        slider.setRange(min_val, max_val)
        slider.setValue(default_val)
        slider.setFixedHeight(18)
        slider.valueChanged.connect(lambda v: lbl_val.setText(format_value(v)))
        slider.valueChanged.connect(lambda v: label.setText(f"{label_text}: {format_value(v)}"))
        container.addWidget(slider)

        return container, slider, label

    def _pick_color(self, button, current_color, title, apply_color):
        color = QColorDialog.getColor(QColor(current_color), self, title)
        if color.isValid():
            apply_color(color)
            self._update_color_button(button, color)
            self.overlay_updated.emit()

    @staticmethod
    def _clamp_max_above_min(min_spin, max_spin, minimum_gap):
        min_value = min_spin.value()
        max_value = max_spin.value()
        if max_value < min_value + minimum_gap:
            max_value = min_value + minimum_gap
            max_spin.blockSignals(True)
            max_spin.setValue(max_value)
            max_spin.blockSignals(False)
        return min_value, max_value

    def _on_enabled_changed(self, state):
        if self._overlay and not self._updating_ui:
            self._overlay.set_enabled(state == Qt.CheckState.Checked.value)
            self.overlay_updated.emit()

    def _on_geometry_slider_changed(self):
        if self._overlay and not self._updating_ui:
            geometry = self._geometry_from_sliders()
            self._overlay.set_geometry(
                geometry["x"],
                geometry["y"],
                geometry["width"],
                geometry["height"],
            )
            self.refresh_position()
            self.overlay_updated.emit()

    def _on_geometry_changed(self):
        if self._overlay and not self._updating_ui:
            self._overlay.set_geometry(
                self._x_spin.value(),
                self._y_spin.value(),
                self._width_spin.value(),
                self._height_spin.value(),
            )
            self.refresh_position()
            self.overlay_updated.emit()

    def _on_geometry_more_toggled(self, checked):
        self._geometry_more_widget.setVisible(checked)
        self._geometry_more_button.setText("Less" if checked else "More")
        self._set_button_icon(
            self._geometry_more_button,
            "fa5s.chevron-up" if checked else "fa5s.chevron-down",
        )

    def _on_opacity_changed(self, value):
        if self._overlay and not self._updating_ui:
            self._overlay.set_opacity(value / 100.0)
            self.overlay_updated.emit()

    def _on_channel_changed(self, channel_name):
        if self._overlay and not self._updating_ui:
            channel = channel_name if channel_name != "None" else None
            if getattr(self._overlay, "overlay_type", "") == "input_hud":
                self._overlay.set_input_hud_throttle_channel(channel)
            else:
                self._overlay.set_channel(channel)
                if getattr(self._overlay, "overlay_type", "") == "text":
                    self._sync_text_graph_range_fields()
            self.overlay_updated.emit()

    def _on_channel_x_changed(self, channel_name):
        if self._overlay and not self._updating_ui:
            channel = channel_name if channel_name != "None" else None
            if getattr(self._overlay, "overlay_type", "") == "input_hud":
                self._overlay.set_input_hud_brake_channel(channel)
            else:
                self._overlay.set_channel_x(channel)
            self.overlay_updated.emit()

    def _on_channel_y_changed(self, channel_name):
        if self._overlay and not self._updating_ui:
            channel = channel_name if channel_name != "None" else None
            if getattr(self._overlay, "overlay_type", "") == "input_hud":
                self._overlay.set_input_hud_steering_channel(channel)
            else:
                self._overlay.set_channel_y(channel)
            self.overlay_updated.emit()

    def _on_bg_override_changed(self, state):
        if self._overlay and not self._updating_ui:
            self._overlay.set_background_override(state == Qt.CheckState.Checked.value)
            self._bg_opacity_slider[1].setValue(int(self._overlay.background_opacity * 100))
            self._update_color_button(self._bg_color_button, self._overlay.background_color)
            self.overlay_updated.emit()

    def _on_bg_color_clicked(self):
        if not self._overlay:
            return
        self._pick_color(
            self._bg_color_button,
            self._overlay.background_color,
            "Select Background Color",
            self._overlay.set_background_color,
        )

    def _on_bg_opacity_changed(self, value):
        if self._overlay and not self._updating_ui:
            self._overlay.set_background_opacity(value / 100.0)
            self.overlay_updated.emit()

    def _on_text_format_changed(self, text):
        if self._overlay and not self._updating_ui:
            try:
                validate_value_format(text)
            except OverlayValidationError as exc:
                self._set_validation_feedback(
                    self._text_format_input, self._text_format_error, str(exc)
                )
                return
            self._set_validation_feedback(self._text_format_input, self._text_format_error)
            self._overlay.set_text_format(text)
            self.overlay_updated.emit()

    def _on_text_title_changed(self, text):
        if self._overlay and not self._updating_ui:
            self._overlay.set_text_title(text)
            self.overlay_updated.emit()

    def _on_text_size_changed(self, value):
        if self._overlay and not self._updating_ui:
            self._overlay.set_text_size(value)
            if not getattr(self._overlay, "text_title_size_overridden", False):
                self._text_title_size_slider[1].blockSignals(True)
                self._text_title_size_slider[1].setValue(value)
                self._text_title_size_slider[1].blockSignals(False)
            self.overlay_updated.emit()

    def _on_text_title_size_changed(self, value):
        if self._overlay and not self._updating_ui:
            self._overlay.set_text_title_size(value)
            self.overlay_updated.emit()

    def _on_text_color_clicked(self):
        if not self._overlay:
            return
        self._pick_color(
            self._text_color_button,
            self._overlay.text_color,
            "Select Text Color",
            self._overlay.set_text_color,
        )

    def _on_text_show_graph_changed(self, state):
        if self._overlay and not self._updating_ui:
            self._overlay.set_text_show_graph(state == Qt.CheckState.Checked.value)
            self.overlay_updated.emit()

    def _on_text_graph_range_changed(self, _value):
        if self._overlay and not self._updating_ui:
            min_value, max_value = self._clamp_max_above_min(
                self._text_graph_min_spin, self._text_graph_max_spin, 1.0
            )
            self._overlay.set_text_graph_range(min_value, max_value)
            self.overlay_updated.emit()

    def _on_text_graph_color_clicked(self):
        if not self._overlay:
            return
        self._pick_color(
            self._text_graph_color_button,
            self._overlay.text_graph_line_color,
            "Select Graph Line Color",
            self._overlay.set_text_graph_line_color,
        )

    def _on_text_graph_minor_changed(self, _value):
        if self._overlay and not self._updating_ui:
            self._overlay.set_text_graph_minor_lines(
                self._text_graph_minor_checkbox.isChecked(),
                self._text_graph_minor_interval_spin.value(),
            )
            self.overlay_updated.emit()

    def _on_bar_orientation_changed(self, orientation):
        if self._overlay and not self._updating_ui:
            self._overlay.set_bar_orientation(orientation)
            self._bar_width_spin.setValue(getattr(self._overlay, "bar_width", 90))
            self._bar_height_spin.setValue(getattr(self._overlay, "bar_height", 110))
            self.overlay_updated.emit()

    def _on_bar_range_changed(self, _value):
        if self._overlay and not self._updating_ui:
            self._overlay.set_bar_range(self._bar_min_spin.value(), self._bar_max_spin.value())
            self.overlay_updated.emit()

    def _on_bar_label_changed(self, text):
        if self._overlay and not self._updating_ui:
            self._overlay.set_bar_label(text)
            self.overlay_updated.emit()

    def _on_bar_size_changed(self, _value):
        if self._overlay and not self._updating_ui:
            self._overlay.set_bar_size(self._bar_width_spin.value(), self._bar_height_spin.value())
            self._set_overlay_geometry_size(
                self._bar_width_spin.value(), self._bar_height_spin.value()
            )
            self.overlay_updated.emit()

    def _on_bar_value_format_changed(self, text):
        if self._overlay and not self._updating_ui:
            try:
                validate_value_format(text)
            except OverlayValidationError as exc:
                self._set_validation_feedback(
                    self._bar_value_format_input,
                    self._bar_value_format_error,
                    str(exc),
                )
                return
            self._set_validation_feedback(
                self._bar_value_format_input, self._bar_value_format_error
            )
            self._overlay.set_bar_value_format(text)
            self.overlay_updated.emit()

    def _on_bar_show_value_changed(self, state):
        if self._overlay and not self._updating_ui:
            self._overlay.set_bar_show_value(state == Qt.CheckState.Checked.value)
            self.overlay_updated.emit()

    def _on_bar_color_clicked(self):
        if not self._overlay:
            return
        self._pick_color(
            self._bar_color_button,
            self._overlay.bar_color,
            "Select Bar Color",
            self._overlay.set_bar_color,
        )

    def _on_logo_select_clicked(self):
        if not self._overlay:
            return
        current = getattr(self._overlay, "logo_path", "")
        path, _selected_filter = QFileDialog.getOpenFileName(
            self,
            "Select Logo",
            current,
            "Images (*.png *.jpg *.jpeg *.bmp *.webp *.gif);;All Files (*)",
        )
        if path:
            self._overlay.set_logo_path(path)
            self._logo_path_label.setText(path)
            self._updating_ui = True
            try:
                geometry = getattr(self._overlay, "geometry", {})
                self._logo_width_spin.setValue(
                    int(round(geometry.get("width", getattr(self._overlay, "logo_width", 180))))
                )
                self._logo_height_spin.setValue(
                    int(round(geometry.get("height", getattr(self._overlay, "logo_height", 100))))
                )
            finally:
                self._updating_ui = False
            self.overlay_updated.emit()

    def _on_logo_size_changed(self, _value):
        if self._overlay and not self._updating_ui:
            self._overlay.set_logo_size(
                self._logo_width_spin.value(), self._logo_height_spin.value()
            )
            self._set_overlay_geometry_size(
                self._logo_width_spin.value(), self._logo_height_spin.value()
            )
            self.overlay_updated.emit()

    def _on_input_hud_steering_range_changed(self, value):
        if self._overlay and not self._updating_ui:
            self._overlay.set_input_hud_steering_degrees_range(value)
            self.overlay_updated.emit()

    def _on_gg_max_changed(self, value):
        if self._overlay and not self._updating_ui:
            max_g = value / 10.0
            self._overlay.set_gg_max(max_g)
            self._gg_max_slider[2].setText(f"G Scale: {max_g:.1f}")
            self._sync_gg_tick_limits(max_g)
            self.overlay_updated.emit()

    def _on_gg_tail_changed(self, value):
        if self._overlay and not self._updating_ui:
            self._overlay.set_gg_tail_seconds(value)
            self.overlay_updated.emit()

    def _on_gg_ticks_changed(self, _value):
        if self._overlay and not self._updating_ui:
            self._overlay.set_gg_radial_ticks(
                self._gg_major_tick_spin.value(),
                self._gg_minor_tick_spin.value(),
            )
            self.overlay_updated.emit()

    def _on_gg_transforms_changed(self):
        if self._overlay and not self._updating_ui:
            x_error = ""
            y_error = ""
            try:
                validate_gg_transform(self._gg_x_transform_input.text())
            except OverlayValidationError as exc:
                x_error = str(exc)
            try:
                validate_gg_transform(self._gg_y_transform_input.text())
            except OverlayValidationError as exc:
                y_error = str(exc)

            self._set_validation_feedback(
                self._gg_x_transform_input, self._gg_x_transform_error, x_error
            )
            self._set_validation_feedback(
                self._gg_y_transform_input, self._gg_y_transform_error, y_error
            )
            if x_error or y_error:
                return

            self._overlay.set_gg_transforms(
                self._gg_x_transform_input.text(),
                self._gg_y_transform_input.text(),
            )
            self.overlay_updated.emit()

    def _on_gg_axis_visibility_changed(self, state):
        if self._overlay and not self._updating_ui:
            self._overlay.set_gg_axis_visibility(state == Qt.CheckState.Checked.value)
            self.overlay_updated.emit()

    def _on_gg_titles_changed(self):
        if self._overlay and not self._updating_ui:
            self._overlay.set_gg_titles(
                self._gg_x_title_input.text(), self._gg_y_title_input.text()
            )
            self.overlay_updated.emit()

    def _on_gps_window_changed(self, _value):
        if self._overlay and not self._updating_ui:
            self._overlay.set_gps_window(
                self._gps_before_spin.value(), self._gps_after_spin.value()
            )
            self.overlay_updated.emit()

    def _on_gps_arrow_changed(self, value):
        if self._overlay and not self._updating_ui:
            self._overlay.set_gps_arrow_size(value)
            self.overlay_updated.emit()

    def _on_gps_speedometer_size_changed(self, value):
        if self._overlay and not self._updating_ui:
            self._overlay.set_gps_speedometer_size(value)
            self.overlay_updated.emit()

    def _on_gps_speed_label_changed(self, text):
        if self._overlay and not self._updating_ui:
            self._overlay.set_gps_speed_label(text)
            self.overlay_updated.emit()

    def _on_gauge_text_changed(self):
        if self._overlay and not self._updating_ui:
            self._overlay.set_gauge_speed_unit_text(self._gauge_speed_unit_input.text())
            self._overlay.set_gauge_rpm_label_text(self._gauge_rpm_label_input.text())
            self.overlay_updated.emit()

    def _on_gauge_rpm_range_changed(self, _value):
        if self._overlay and not self._updating_ui:
            min_rpm, max_rpm = self._clamp_max_above_min(
                self._gauge_min_rpm_spin, self._gauge_max_rpm_spin, 100
            )
            self._overlay.set_gauge_rpm_range(min_rpm, max_rpm)
            self.overlay_updated.emit()

    def _on_gauge_tick_steps_changed(self, _value):
        if self._overlay and not self._updating_ui:
            minor, major = self._clamp_max_above_min(
                self._gauge_minor_tick_spin, self._gauge_major_tick_spin, 0
            )
            self._overlay.set_gauge_tick_steps(minor, major)
            self.overlay_updated.emit()

    def _on_gauge_label_divisor_changed(self, value):
        if self._overlay and not self._updating_ui:
            self._overlay.set_gauge_label_divisor(value)
            self.overlay_updated.emit()

    def _on_gauge_shift_enabled_changed(self, state):
        if self._overlay and not self._updating_ui:
            self._overlay.set_gauge_shift_lights_enabled(state == Qt.CheckState.Checked.value)
            self.overlay_updated.emit()

    def _on_gauge_shift_range_changed(self, _value):
        if self._overlay and not self._updating_ui:
            start, end = self._clamp_max_above_min(
                self._gauge_shift_start_spin, self._gauge_shift_end_spin, 100
            )
            self._overlay.set_gauge_shift_range(start, end)
            self.overlay_updated.emit()

    def _on_gauge_shift_color_clicked(self, role):
        if not self._overlay:
            return
        attr = f"gauge_shift_{role}_color"
        current = getattr(self._overlay, attr, QColor(T.TEXT_ON_ACCENT))
        button = getattr(self, f"_gauge_shift_{role}_button")
        self._pick_color(
            button,
            current,
            f"Select {role.title()} Color",
            lambda color: self._overlay.set_gauge_shift_color(role, color),
        )

    def _on_toggle(self):
        self._collapsed = not self._collapsed
        if self._collapsed:
            self.setFixedWidth(40)
            self._toggle_button.setText("")
            self._set_button_icon(self._toggle_button, "fa5s.chevron-right")
        else:
            self.setMinimumWidth(260)
            self.setMaximumWidth(16777215)
            self._toggle_button.setText("Hide")
            self._set_button_icon(self._toggle_button, "fa5s.chevron-left")

    def set_toggle_visible(self, visible):
        self._toggle_button.setVisible(visible)

    def _refresh_validation_feedback(self):
        fields = [
            (self._text_format_input, self._text_format_error),
            (self._bar_value_format_input, self._bar_value_format_error),
            (self._gg_x_transform_input, self._gg_x_transform_error),
            (self._gg_y_transform_input, self._gg_y_transform_error),
        ]
        if not self._overlay:
            for line_edit, label in fields:
                self._set_validation_feedback(line_edit, label)
            return

        overlay_type = getattr(self._overlay, "overlay_type", "")
        if overlay_type == "text":
            self._refresh_field_validation(
                self._text_format_input,
                self._text_format_error,
                validate_value_format,
            )
        else:
            self._set_validation_feedback(self._text_format_input, self._text_format_error)

        if overlay_type == "bar":
            self._refresh_field_validation(
                self._bar_value_format_input,
                self._bar_value_format_error,
                validate_value_format,
            )
        else:
            self._set_validation_feedback(
                self._bar_value_format_input, self._bar_value_format_error
            )

        if overlay_type == "gg":
            self._refresh_field_validation(
                self._gg_x_transform_input,
                self._gg_x_transform_error,
                validate_gg_transform,
            )
            self._refresh_field_validation(
                self._gg_y_transform_input,
                self._gg_y_transform_error,
                validate_gg_transform,
            )
        else:
            self._set_validation_feedback(
                self._gg_x_transform_input, self._gg_x_transform_error
            )
            self._set_validation_feedback(
                self._gg_y_transform_input, self._gg_y_transform_error
            )

    def _refresh_field_validation(self, line_edit, label, validator):
        try:
            validator(line_edit.text())
        except OverlayValidationError as exc:
            self._set_validation_feedback(line_edit, label, str(exc))
            return
        self._set_validation_feedback(line_edit, label)

    def set_overlay(self, overlay):
        self._updating_ui = True
        self._overlay = overlay
        try:
            if overlay:
                self._enabled_checkbox.setChecked(getattr(overlay, "enabled", True))
                self._sync_geometry_fields(overlay)
                self._opacity_slider[1].setValue(int(getattr(overlay, "opacity", 1.0) * 100))

                self._bg_override_checkbox.setChecked(
                    getattr(overlay, "background_override", False)
                )
                bg_color = getattr(overlay, "background_color", QColor(T.TEXT_ON_ACCENT))
                self._update_color_button(self._bg_color_button, bg_color)
                self._bg_opacity_slider[1].setValue(
                    int(getattr(overlay, "background_opacity", 0.35) * 100)
                )

                overlay_type = getattr(overlay, "overlay_type", "")
                is_gauge = overlay_type == "gauge"
                is_input_hud = overlay_type == "input_hud"
                self._text_section.setVisible(overlay_type == "text")
                self._bar_section.setVisible(overlay_type == "bar")
                self._logo_section.setVisible(overlay_type == "logo")
                self._input_hud_section.setVisible(is_input_hud)
                self._gg_section.setVisible(overlay_type == "gg")
                self._gps_section.setVisible(overlay_type == "gps")
                self._gauge_section.setVisible(is_gauge)
                for widget in self._background_widgets:
                    widget.setVisible(not is_gauge)
                self._set_layout_visible(self._bg_opacity_slider[0], not is_gauge)
                self._channel_section_label.setVisible(overlay_type != "logo")

                if overlay_type == "gg":
                    self._channel_combo.hide()
                    self._channel_label.hide()
                    self._channel_x_label.show()
                    self._channel_x_combo.show()
                    self._channel_y_label.show()
                    self._channel_y_combo.show()
                    self._channel_x_label.setText("X Channel")
                    self._channel_y_label.setText("Y Channel")
                elif is_input_hud:
                    self._channel_combo.show()
                    self._channel_label.show()
                    self._channel_x_label.show()
                    self._channel_x_combo.show()
                    self._channel_y_label.show()
                    self._channel_y_combo.show()
                    self._channel_label.setText("Throttle Channel")
                    self._channel_x_label.setText("Brake Channel")
                    self._channel_y_label.setText("Steering Channel")
                elif overlay_type == "logo":
                    self._channel_combo.hide()
                    self._channel_label.hide()
                    self._channel_x_label.hide()
                    self._channel_x_combo.hide()
                    self._channel_y_label.hide()
                    self._channel_y_combo.hide()
                else:
                    self._channel_combo.show()
                    self._channel_label.show()
                    self._channel_x_label.hide()
                    self._channel_x_combo.hide()
                    self._channel_y_label.hide()
                    self._channel_y_combo.hide()
                    self._channel_label.setText(
                        "Speed Channel" if overlay_type == "gps" else "Channel"
                    )

                if is_input_hud:
                    channel = getattr(overlay, "input_hud_throttle_channel", None)
                    channel_x = getattr(overlay, "input_hud_brake_channel", None)
                    channel_y = getattr(overlay, "input_hud_steering_channel", None)
                else:
                    channel = getattr(overlay, "channel", None)
                    channel_x = getattr(overlay, "channel_x", None)
                    channel_y = getattr(overlay, "channel_y", None)

                self._channel_selector.set_current_channel(channel)
                self._channel_x_selector.set_current_channel(channel_x)
                self._channel_y_selector.set_current_channel(channel_y)

                if overlay_type == "text":
                    self._text_title_input.setText(getattr(overlay, "text_title", ""))
                    self._text_format_input.setText(getattr(overlay, "text_format", "{value}"))
                    self._text_size_slider[1].setValue(getattr(overlay, "text_size", 18))
                    self._text_title_size_slider[1].setValue(
                        getattr(overlay, "text_title_size", getattr(overlay, "text_size", 18))
                    )
                    self._update_color_button(
                        self._text_color_button,
                        getattr(overlay, "text_color", QColor(T.TEXT_ON_ACCENT)),
                    )
                    self._text_show_graph_checkbox.setChecked(
                        getattr(overlay, "text_show_graph", True)
                    )
                    self._sync_text_graph_range_fields()
                    self._text_graph_minor_checkbox.setChecked(
                        getattr(overlay, "text_graph_show_minor", False)
                    )
                    self._text_graph_minor_interval_spin.setValue(
                        getattr(overlay, "text_graph_minor_interval", 10.0)
                    )
                    self._update_color_button(
                        self._text_graph_color_button,
                        getattr(overlay, "text_graph_line_color", QColor(T.ACCENT)),
                    )

                if overlay_type == "bar":
                    self._bar_orientation_combo.setCurrentText(
                        getattr(overlay, "bar_orientation", "vertical")
                    )
                    geometry = getattr(overlay, "geometry", {})
                    self._bar_width_spin.setValue(
                        int(round(geometry.get("width", getattr(overlay, "bar_width", 90))))
                    )
                    self._bar_height_spin.setValue(
                        int(round(geometry.get("height", getattr(overlay, "bar_height", 110))))
                    )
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
                        getattr(overlay, "bar_color", QColor(T.INSTRUMENT_BAR_DEFAULT)),
                    )

                if overlay_type == "logo":
                    logo_path = getattr(overlay, "logo_path", "")
                    self._logo_path_label.setText(logo_path if logo_path else "No logo selected")
                    geometry = getattr(overlay, "geometry", {})
                    self._logo_width_spin.setValue(
                        int(round(geometry.get("width", getattr(overlay, "logo_width", 180))))
                    )
                    self._logo_height_spin.setValue(
                        int(round(geometry.get("height", getattr(overlay, "logo_height", 100))))
                    )

                if is_input_hud:
                    self._input_hud_steering_range_spin.setValue(
                        getattr(overlay, "input_hud_steering_degrees_range", 450.0)
                    )

                if overlay_type == "gg":
                    gg_max = getattr(overlay, "gg_max", 2.0)
                    self._gg_max_slider[1].setValue(int(gg_max * 10))
                    self._gg_max_slider[2].setText(f"G Scale: {gg_max:.1f}")
                    self._sync_gg_tick_limits(gg_max)
                    self._gg_major_tick_spin.setValue(getattr(overlay, "gg_major_tick", 1.0))
                    self._gg_minor_tick_spin.setValue(getattr(overlay, "gg_minor_tick", 0.5))
                    self._gg_tail_spin.setValue(getattr(overlay, "gg_tail_seconds", 3.0))
                    self._gg_x_transform_input.setText(getattr(overlay, "gg_x_transform", "x"))
                    self._gg_y_transform_input.setText(getattr(overlay, "gg_y_transform", "x"))
                    self._gg_axis_checkbox.setChecked(getattr(overlay, "gg_show_axes", True))
                    self._gg_x_title_input.setText(getattr(overlay, "gg_x_title", ""))
                    self._gg_y_title_input.setText(getattr(overlay, "gg_y_title", ""))

                if overlay_type == "gps":
                    self._gps_before_spin.setValue(getattr(overlay, "gps_window_before", 10.0))
                    self._gps_after_spin.setValue(getattr(overlay, "gps_window_after", 10.0))
                    self._gps_arrow_slider[1].setValue(getattr(overlay, "gps_arrow_size", 70))
                    self._gps_speedometer_slider[1].setValue(
                        getattr(overlay, "gps_speedometer_size", 100)
                    )
                    self._gps_speed_label_input.setText(getattr(overlay, "gps_speed_label", "km/h"))

                if overlay_type == "gauge":
                    self._gauge_speed_unit_input.setText(
                        getattr(overlay, "gauge_speed_unit_text", "km/h")
                    )
                    self._gauge_rpm_label_input.setText(
                        getattr(overlay, "gauge_rpm_label_text", "RPM \u00d7 100")
                    )
                    self._gauge_min_rpm_spin.setValue(getattr(overlay, "gauge_min_rpm", 0))
                    self._gauge_max_rpm_spin.setValue(getattr(overlay, "gauge_max_rpm", 12000))
                    self._gauge_minor_tick_spin.setValue(
                        getattr(overlay, "gauge_minor_tick_rpm", 250)
                    )
                    self._gauge_major_tick_spin.setValue(
                        getattr(overlay, "gauge_major_tick_rpm", 1000)
                    )
                    self._gauge_label_divisor_spin.setValue(
                        getattr(overlay, "gauge_label_divisor", 1000)
                    )
                    self._gauge_shift_checkbox.setChecked(
                        getattr(overlay, "gauge_shift_lights_enabled", True)
                    )
                    self._gauge_shift_start_spin.setValue(
                        getattr(overlay, "gauge_shift_start_rpm", 7000)
                    )
                    self._gauge_shift_end_spin.setValue(
                        getattr(overlay, "gauge_shift_end_rpm", 10000)
                    )
                    self._update_color_button(
                        self._gauge_shift_yellow_button,
                        getattr(
                            overlay,
                            "gauge_shift_yellow_color",
                            QColor(T.INSTRUMENT_SHIFT_YELLOW),
                        ),
                    )
                    self._update_color_button(
                        self._gauge_shift_orange_button,
                        getattr(
                            overlay,
                            "gauge_shift_orange_color",
                            QColor(T.INSTRUMENT_SHIFT_ORANGE),
                        ),
                    )
                    self._update_color_button(
                        self._gauge_shift_red_button,
                        getattr(
                            overlay,
                            "gauge_shift_red_color",
                            QColor(T.INSTRUMENT_SHIFT_RED),
                        ),
                    )
            else:
                self._text_section.hide()
                self._bar_section.hide()
                self._logo_section.hide()
                self._input_hud_section.hide()
                self._gg_section.hide()
                self._gps_section.hide()
                self._gauge_section.hide()
                for widget in self._background_widgets:
                    widget.show()
                self._set_layout_visible(self._bg_opacity_slider[0], True)
                self._channel_section_label.show()
                self._channel_combo.show()
                self._channel_label.show()
                self._channel_label.setText("Channel")
                self._channel_x_label.hide()
                self._channel_x_combo.hide()
                self._channel_y_label.hide()
                self._channel_y_combo.hide()
        finally:
            self._updating_ui = False
        self._refresh_validation_feedback()

    def set_channels(self, channels):
        was_updating = self._updating_ui
        self._updating_ui = True
        try:
            self._channel_selector.set_channels(channels)
            self._channel_x_selector.set_channels(channels)
            self._channel_y_selector.set_channels(channels)
        finally:
            self._updating_ui = was_updating

    def _geometry_from_sliders(self):
        geometry = getattr(
            self._overlay,
            "geometry",
            {"x": 0.0, "y": 0.0, "width": 1.0, "height": 1.0},
        )
        canvas_width, canvas_height = getattr(self._overlay, "canvas_size", (1.0, 1.0))
        intrinsic_width, intrinsic_height = getattr(
            self._overlay,
            "intrinsic_size",
            (geometry.get("width", 1.0), geometry.get("height", 1.0)),
        )
        scale = self._scale_slider[1].value() / 100.0
        width = min(max(1.0, intrinsic_width * scale), max(1.0, canvas_width))
        height = min(max(1.0, intrinsic_height * scale), max(1.0, canvas_height))
        available_w = max(0.0, canvas_width - width)
        available_h = max(0.0, canvas_height - height)
        x = available_w * (self._x_slider[1].value() / 1000.0)
        y = available_h * (self._y_slider[1].value() / 1000.0)
        return {"x": x, "y": y, "width": width, "height": height}

    def _slider_values_from_geometry(self, overlay, geometry):
        canvas_width, canvas_height = getattr(overlay, "canvas_size", (1.0, 1.0))
        intrinsic_width, intrinsic_height = getattr(
            overlay,
            "intrinsic_size",
            (geometry.get("width", 1.0), geometry.get("height", 1.0)),
        )
        available_w = max(1.0, canvas_width - geometry["width"])
        available_h = max(1.0, canvas_height - geometry["height"])
        x_value = int(round(max(0.0, min(1.0, geometry["x"] / available_w)) * 1000))
        y_value = int(round(max(0.0, min(1.0, geometry["y"] / available_h)) * 1000))
        scale_x = geometry["width"] / max(1.0, intrinsic_width)
        scale_y = geometry["height"] / max(1.0, intrinsic_height)
        scale_value = int(round(max(0.1, min(2.0, (scale_x + scale_y) / 2.0)) * 100))
        return x_value, y_value, scale_value

    def _sync_geometry_fields(self, overlay=None):
        overlay = overlay or self._overlay
        if not overlay:
            return
        geometry = getattr(overlay, "geometry", None)
        if not geometry:
            return
        canvas_width, canvas_height = getattr(overlay, "canvas_size", (100000, 100000))
        max_x = max(0, int(canvas_width))
        max_y = max(0, int(canvas_height))
        self._x_spin.setRange(0, max_x)
        self._y_spin.setRange(0, max_y)
        self._width_spin.setRange(1, max(1, int(canvas_width)))
        self._height_spin.setRange(1, max(1, int(canvas_height)))
        self._x_spin.setValue(int(round(geometry["x"])))
        self._y_spin.setValue(int(round(geometry["y"])))
        self._width_spin.setValue(int(round(geometry["width"])))
        self._height_spin.setValue(int(round(geometry["height"])))
        x_value, y_value, scale_value = self._slider_values_from_geometry(overlay, geometry)
        self._x_slider[1].setValue(x_value)
        self._y_slider[1].setValue(y_value)
        self._scale_slider[1].setValue(scale_value)
        self._geometry_summary_label.setText(
            f"X {int(round(geometry['x']))} px | Y {int(round(geometry['y']))} px | "
            f"{int(round(geometry['width']))} x {int(round(geometry['height']))} px"
        )
        overlay_type = getattr(overlay, "overlay_type", "")
        if overlay_type == "bar":
            self._bar_width_spin.setValue(int(round(geometry["width"])))
            self._bar_height_spin.setValue(int(round(geometry["height"])))
        if overlay_type == "logo":
            self._logo_width_spin.setValue(int(round(geometry["width"])))
            self._logo_height_spin.setValue(int(round(geometry["height"])))

    def _set_overlay_geometry_size(self, width, height):
        if not self._overlay:
            return
        geometry = getattr(self._overlay, "geometry", None)
        if not geometry:
            return
        self._overlay.set_geometry(geometry["x"], geometry["y"], width, height)
        self._update_position_pixels()

    def _update_position_pixels(self):
        if not self._overlay:
            return
        was_updating = self._updating_ui
        self._updating_ui = True
        try:
            self._sync_geometry_fields()
        finally:
            self._updating_ui = was_updating

    def refresh_position(self):
        self._update_position_pixels()

    def _sync_text_graph_range_fields(self):
        if not self._overlay:
            return
        min_value = getattr(self._overlay, "text_graph_min", 0.0)
        max_value = getattr(self._overlay, "text_graph_max", 100.0)
        self._text_graph_min_spin.blockSignals(True)
        self._text_graph_max_spin.blockSignals(True)
        self._text_graph_min_spin.setValue(min_value)
        self._text_graph_max_spin.setValue(max_value)
        self._text_graph_min_spin.blockSignals(False)
        self._text_graph_max_spin.blockSignals(False)

    def _sync_gg_tick_limits(self, max_g):
        major = min(max_g, self._gg_major_tick_spin.value())
        minor = min(max_g, self._gg_minor_tick_spin.value())
        self._gg_major_tick_spin.setMaximum(max_g)
        self._gg_minor_tick_spin.setMaximum(max_g)
        self._gg_major_tick_spin.setValue(max(0.1, major))
        self._gg_minor_tick_spin.setValue(max(0.1, minor))

    def _update_color_button(self, button, color):
        text_color = T.INSTRUMENT_TEXT_BG if color.lightness() > 180 else T.TEXT_ON_ACCENT
        button.setStyleSheet(f"background-color: {color.name()}; color: {text_color};")
