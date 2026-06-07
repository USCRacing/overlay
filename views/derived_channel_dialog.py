import re

from PyQt6.QtCore import Qt
from PyQt6.QtGui import QColor, QSyntaxHighlighter, QTextCharFormat
from PyQt6.QtWidgets import (
    QDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QSplitter,
    QVBoxLayout,
    QWidget,
)

import utils.theme as T
from utils.derived_channel import FormulaError, evaluate_formula_samples, summarize_values
from widgets.channel_selector import attach_channel_completer, filter_channel_names


class FormulaHighlighter(QSyntaxHighlighter):
    def __init__(self, document):
        super().__init__(document)
        self._channel_format = QTextCharFormat()
        self._channel_format.setForeground(QColor(T.DATA_CYAN))
        self._channel_format.setFontWeight(600)

        self._function_format = QTextCharFormat()
        self._function_format.setForeground(QColor(T.ACCENT))

    def highlightBlock(self, text):
        for match in re.finditer(r'ch\("([^"\\]|\\.)*"\)', text):
            self.setFormat(match.start(), match.end() - match.start(), self._channel_format)
        function_pattern = r"\b(abs|min|max|sqrt|sin|cos|tan|radians|degrees|log|exp)\b"
        for match in re.finditer(function_pattern, text):
            self.setFormat(match.start(), match.end() - match.start(), self._function_format)


class DerivedChannelDialog(QDialog):
    def __init__(self, telemetry_data, parent=None):
        super().__init__(parent)
        self._telemetry_data = telemetry_data
        self._result = None
        self._last_preview = None
        self._last_preview_key = None
        self._editing_name = None
        self.setWindowTitle("Math Channel")
        self.setModal(True)
        self.setMinimumSize(860, 620)
        self._setup_ui()
        self._populate_channels()
        self._populate_defined_channels()

    @property
    def result_data(self):
        return self._result

    def _section_label(self, text):
        label = QLabel(text.upper())
        label.setStyleSheet(
            f"color: {T.TEXT_MUTED}; font-size: 10px; font-weight: 600;"
            f" letter-spacing: 0.8px; background: transparent;"
        )
        return label

    def _divider(self):
        line = QFrame()
        line.setFrameShape(QFrame.Shape.HLine)
        line.setFixedHeight(1)
        line.setStyleSheet(f"background: {T.BORDER_SUBTLE}; border: none;")
        return line

    def _setup_ui(self):
        self.setStyleSheet(f"QDialog {{ background-color: {T.BG_PANEL}; }}")

        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)

        header = QWidget()
        header.setFixedHeight(48)
        header.setStyleSheet(
            f"background-color: {T.BG_SURFACE}; border-bottom: 1px solid {T.BORDER_SUBTLE};"
        )
        header_layout = QHBoxLayout(header)
        header_layout.setContentsMargins(20, 0, 20, 0)
        title = QLabel("Math Channel")
        title.setStyleSheet(
            f"color: {T.TEXT_PRIMARY}; font-size: 14px; font-weight: 600;"
            " background: transparent;"
        )
        header_layout.addWidget(title)
        outer.addWidget(header)

        body = QWidget()
        body.setStyleSheet("background: transparent;")
        body_layout = QVBoxLayout(body)
        body_layout.setContentsMargins(20, 18, 20, 18)
        body_layout.setSpacing(12)

        name_row = QHBoxLayout()
        name_col = QVBoxLayout()
        name_col.addWidget(self._section_label("Output Name"))
        self.name_edit = QLineEdit()
        self.name_edit.setPlaceholderText("Speed_kmh")
        self.name_edit.setFixedHeight(T.CONTROL_HEIGHT_MD)
        name_col.addWidget(self.name_edit)
        name_row.addLayout(name_col, stretch=2)

        unit_col = QVBoxLayout()
        unit_col.addWidget(self._section_label("Unit"))
        self.unit_edit = QLineEdit()
        self.unit_edit.setPlaceholderText("optional")
        self.unit_edit.setFixedHeight(T.CONTROL_HEIGHT_MD)
        unit_col.addWidget(self.unit_edit)
        name_row.addLayout(unit_col, stretch=1)

        base_col = QVBoxLayout()
        base_col.addWidget(self._section_label("Base Channel"))
        self.base_combo = QLineEdit()
        self.base_combo.setFixedHeight(T.CONTROL_HEIGHT_MD)
        self.base_combo.setPlaceholderText("Search channels...")
        self.base_combo.setToolTip(
            "Sets the new channel's timestamps and sample rate. Other channels are interpolated "
            "onto this timeline."
        )
        self.base_selector = attach_channel_completer(self.base_combo, include_empty=False)
        base_col.addWidget(self.base_combo)
        name_row.addLayout(base_col, stretch=2)
        body_layout.addLayout(name_row)

        body_layout.addWidget(self._divider())

        splitter = QSplitter(Qt.Orientation.Horizontal)
        splitter.setHandleWidth(1)

        formula_panel = QWidget()
        formula_panel.setStyleSheet("background: transparent;")
        formula_layout = QVBoxLayout(formula_panel)
        formula_layout.setContentsMargins(0, 0, 10, 0)
        formula_layout.setSpacing(8)
        formula_layout.addWidget(self._section_label("Formula"))

        self.formula_edit = QPlainTextEdit()
        self.formula_edit.setPlaceholderText('ch("GPS.Speed") * 3.6')
        self.formula_edit.setTabChangesFocus(True)
        self.formula_edit.setFont(T.font_mono())
        self.formula_edit.setStyleSheet(
            f"QPlainTextEdit {{ background-color: {T.BG_INPUT};"
            f" border: 1px solid {T.BORDER_DEFAULT}; border-radius: {T.RADIUS_SM}px;"
            f" color: {T.TEXT_PRIMARY}; padding: 8px; }}"
        )
        self._highlighter = FormulaHighlighter(self.formula_edit.document())
        formula_layout.addWidget(self.formula_edit, stretch=1)

        hint = QLabel(
            'Use exact channel names with ch("Name"). Example: sqrt(ch("LatG")**2 + ch("LonG")**2)'
        )
        hint.setWordWrap(True)
        hint.setStyleSheet(f"color: {T.TEXT_SECONDARY}; font-size: 11px; background: transparent;")
        formula_layout.addWidget(hint)
        splitter.addWidget(formula_panel)

        channel_panel = QWidget()
        channel_panel.setStyleSheet("background: transparent;")
        channel_layout = QVBoxLayout(channel_panel)
        channel_layout.setContentsMargins(10, 0, 0, 0)
        channel_layout.setSpacing(8)

        defined_header = QHBoxLayout()
        defined_header.addWidget(self._section_label("Defined Math Channels"))
        defined_header.addStretch()
        new_button = QPushButton("New")
        new_button.setFixedHeight(T.CONTROL_HEIGHT_SM)
        new_button.clicked.connect(self._clear_editor)
        defined_header.addWidget(new_button)
        channel_layout.addLayout(defined_header)

        self.defined_list = QListWidget()
        self.defined_list.setFixedHeight(112)
        self.defined_list.setStyleSheet(
            f"QListWidget {{ background-color: {T.BG_INPUT};"
            f" border: 1px solid {T.BORDER_DEFAULT}; border-radius: {T.RADIUS_SM}px;"
            f" color: {T.TEXT_PRIMARY}; }}"
            f"QListWidget::item {{ padding: 5px 8px; }}"
            f"QListWidget::item:selected {{ background-color: {T.ACCENT_MUTED}; }}"
        )
        self.defined_list.currentTextChanged.connect(self._load_defined_channel)
        channel_layout.addWidget(self.defined_list)

        channel_header = QHBoxLayout()
        channel_header.addWidget(self._section_label("Channels"))
        channel_header.addStretch()
        insert_button = QPushButton("Insert")
        insert_button.setFixedHeight(T.CONTROL_HEIGHT_SM)
        insert_button.clicked.connect(self._insert_selected_channel)
        channel_header.addWidget(insert_button)
        channel_layout.addLayout(channel_header)

        self.search_edit = QLineEdit()
        self.search_edit.setPlaceholderText("Search channels...")
        self.search_edit.setFixedHeight(T.CONTROL_HEIGHT_SM)
        self.search_edit.textChanged.connect(self._filter_channels)
        channel_layout.addWidget(self.search_edit)

        self.channel_list = QListWidget()
        self.channel_list.setMaximumHeight(210)
        self.channel_list.setStyleSheet(
            f"QListWidget {{ background-color: {T.BG_INPUT};"
            f" border: 1px solid {T.BORDER_DEFAULT}; border-radius: {T.RADIUS_SM}px;"
            f" color: {T.TEXT_PRIMARY}; }}"
            f"QListWidget::item {{ padding: 5px 8px; }}"
            f"QListWidget::item:selected {{ background-color: {T.ACCENT_MUTED}; }}"
        )
        self.channel_list.itemDoubleClicked.connect(lambda _item: self._insert_selected_channel())
        channel_layout.addWidget(self.channel_list, stretch=1)
        splitter.addWidget(channel_panel)
        splitter.setSizes([500, 260])

        body_layout.addWidget(splitter, stretch=1)

        self.status_label = QLabel("")
        self.status_label.setWordWrap(True)
        self.status_label.setStyleSheet(
            f"color: {T.TEXT_SECONDARY}; font-size: 11px; background: transparent;"
        )
        self.status_label.hide()
        body_layout.addWidget(self.status_label)

        outer.addWidget(body, stretch=1)

        footer = QWidget()
        footer.setFixedHeight(54)
        footer.setStyleSheet(
            f"background-color: {T.BG_SURFACE}; border-top: 1px solid {T.BORDER_SUBTLE};"
        )
        footer_layout = QHBoxLayout(footer)
        footer_layout.setContentsMargins(20, 0, 20, 0)
        footer_layout.setSpacing(10)
        footer_layout.addStretch()

        cancel_button = QPushButton("Cancel")
        cancel_button.setFixedHeight(T.CONTROL_HEIGHT_SM)
        cancel_button.clicked.connect(self.reject)
        footer_layout.addWidget(cancel_button)

        preview_button = QPushButton("Preview")
        preview_button.setFixedHeight(T.CONTROL_HEIGHT_SM)
        preview_button.clicked.connect(self._preview)
        footer_layout.addWidget(preview_button)

        self.create_button = QPushButton("Create")
        self.create_button.setFixedHeight(T.CONTROL_HEIGHT_SM)
        self.create_button.setProperty("accent", True)
        self.create_button.setStyleSheet(
            f"QPushButton[accent='true'] {{ background-color: {T.ACCENT};"
            f" border: 1px solid {T.ACCENT}; color: #fff; font-weight: 600;"
            f" border-radius: {T.RADIUS_SM}px; padding: 4px 14px; }}"
            f"QPushButton[accent='true']:hover {{ background-color: {T.ACCENT_HOVER}; }}"
        )
        self.create_button.clicked.connect(self._create)
        footer_layout.addWidget(self.create_button)

        outer.addWidget(footer)

    def _populate_channels(self):
        self._all_channels = sorted(
            self._telemetry_data.get_channel_names(), key=lambda v: v.lower()
        )
        self.base_selector.set_channels(self._all_channels)
        self._filter_channels()

    def _populate_defined_channels(self):
        self.defined_list.blockSignals(True)
        self.defined_list.clear()
        for name in sorted(self._telemetry_data.derived_channel_names, key=lambda v: v.lower()):
            self.defined_list.addItem(name)
        self.defined_list.blockSignals(False)

    def _clear_editor(self):
        self._editing_name = None
        self.defined_list.blockSignals(True)
        self.defined_list.clearSelection()
        self.defined_list.setCurrentRow(-1)
        self.defined_list.blockSignals(False)
        self.name_edit.clear()
        self.name_edit.setReadOnly(False)
        self.unit_edit.clear()
        self.formula_edit.clear()
        if self._all_channels:
            self.base_selector.set_current_channel(self._all_channels[0])
        self.create_button.setText("Create")
        self._show_status("", None)

    def _load_defined_channel(self, name):
        if not name:
            return
        definition = self._telemetry_data.get_derived_channel_definition(name)
        if not definition:
            return
        self._editing_name = name
        self.name_edit.setText(definition.get("name") or name)
        self.name_edit.setReadOnly(True)
        self.unit_edit.setText(definition.get("unit") or "")
        self.formula_edit.setPlainText(definition.get("formula") or "")
        base_channel = definition.get("base_channel")
        if base_channel:
            self.base_selector.set_current_channel(base_channel)
        self.create_button.setText("Update")
        self._show_status(f'Editing "{name}".', T.TEXT_SECONDARY)

    def _filter_channels(self):
        filter_text = self.search_edit.text().strip()
        self.channel_list.clear()
        channels = (
            filter_channel_names(self._all_channels, filter_text, limit=80)
            if filter_text
            else self._all_channels[:80]
        )
        for name in channels:
            self.channel_list.addItem(name)

    def _show_status(self, message, color):
        if not message:
            self.status_label.clear()
            self.status_label.hide()
            return
        self.status_label.setStyleSheet(
            f"color: {color or T.TEXT_SECONDARY}; font-size: 11px; background: transparent;"
        )
        self.status_label.setText(message)
        self.status_label.show()

    def _insert_selected_channel(self):
        item = self.channel_list.currentItem()
        if item is None:
            return
        name = item.text().replace("\\", "\\\\").replace('"', '\\"')
        cursor = self.formula_edit.textCursor()
        cursor.insertText(f'ch("{name}")')
        self.formula_edit.setTextCursor(cursor)
        self.formula_edit.setFocus()

    def _current_input_key(self, name, unit, formula, base_channel):
        return (name, unit, formula, base_channel)

    def _validate_inputs(self, confirm_overwrite=False, use_preview_cache=False):
        name = self.name_edit.text().strip()
        if not name:
            raise FormulaError("Enter an output channel name.")
        unit = self.unit_edit.text().strip() or None
        formula = self.formula_edit.toPlainText().strip()
        base_channel = self.base_combo.text().strip()
        if not base_channel:
            raise FormulaError("Choose a base channel.")

        existing = self._telemetry_data.get_channel(name)
        overwrite = False
        if existing is not None:
            if not self._telemetry_data.is_derived_channel(name):
                raise FormulaError(
                    "That name belongs to a parsed log channel and cannot be overwritten."
                )
            if confirm_overwrite and name != self._editing_name:
                response = QMessageBox.question(
                    self,
                    "Overwrite Channel",
                    f'Replace existing derived channel "{name}"?',
                    QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                    QMessageBox.StandardButton.No,
                )
                if response != QMessageBox.StandardButton.Yes:
                    raise FormulaError("Choose a different name or confirm overwrite.")
            overwrite = True

        input_key = self._current_input_key(name, unit, formula, base_channel)
        if use_preview_cache and self._last_preview_key == input_key and self._last_preview:
            result = dict(self._last_preview)
            result["overwrite"] = overwrite
            return result

        data, frequency, references = evaluate_formula_samples(
            self._telemetry_data, formula, base_channel
        )
        summary = summarize_values(data)
        if summary["valid_count"] == 0:
            raise FormulaError("Formula produced no valid finite samples.")

        return {
            "name": name,
            "unit": unit,
            "formula": formula,
            "base_channel": base_channel,
            "data": data,
            "frequency": frequency,
            "references": references,
            "summary": summary,
            "overwrite": overwrite,
        }

    def _preview(self):
        try:
            self._last_preview = self._validate_inputs(confirm_overwrite=False)
            self._last_preview_key = self._current_input_key(
                self._last_preview["name"],
                self._last_preview["unit"],
                self._last_preview["formula"],
                self._last_preview["base_channel"],
            )
        except FormulaError as exc:
            self._last_preview = None
            self._last_preview_key = None
            self._show_status(str(exc), T.ERROR)
            return

        summary = self._last_preview["summary"]
        self._show_status(
            f"Valid: {summary['valid_count']} of {summary['sample_count']} samples, "
            f"min {summary['min']:.3f}, max {summary['max']:.3f}.",
            T.SUCCESS,
        )

    def _create(self):
        try:
            self._result = self._validate_inputs(
                confirm_overwrite=True,
                use_preview_cache=True,
            )
        except FormulaError as exc:
            self._show_status(str(exc), T.ERROR)
            return
        self.accept()
