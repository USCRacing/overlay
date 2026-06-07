from PyQt6.QtWidgets import (
    QDialog,
    QVBoxLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QComboBox,
    QLineEdit,
    QFileDialog,
    QProgressBar,
    QFrame,
    QWidget,
)
from PyQt6.QtCore import pyqtSignal

import utils.theme as T


class ExportDialog(QDialog):
    export_requested = pyqtSignal()
    cancel_requested = pyqtSignal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Export Video")
        self.setModal(True)
        self.setMinimumWidth(480)
        self._busy = False
        self._terminal = False
        self._progress_style = ""
        self._setup_ui()

    def _section_label(self, text: str) -> QLabel:
        lbl = QLabel(text.upper())
        lbl.setStyleSheet(
            f"color: {T.TEXT_MUTED}; font-size: 10px; font-weight: 600;"
            f" letter-spacing: 0.8px; padding: 0; margin: 0;"
        )
        return lbl

    def _divider(self) -> QFrame:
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

        # Header bar
        header = QWidget()
        header.setFixedHeight(48)
        header.setStyleSheet(
            f"background-color: {T.BG_SURFACE}; border-bottom: 1px solid {T.BORDER_SUBTLE};"
        )
        header_layout = QHBoxLayout(header)
        header_layout.setContentsMargins(20, 0, 20, 0)
        title_label = QLabel("Export Video")
        title_label.setStyleSheet(
            f"color: {T.TEXT_PRIMARY}; font-size: 14px; font-weight: 600; background: transparent;"
        )
        header_layout.addWidget(title_label)
        outer.addWidget(header)

        # Body
        body = QWidget()
        body.setStyleSheet(f"background: {T.BG_PANEL};")
        body_layout = QVBoxLayout(body)
        body_layout.setContentsMargins(20, 20, 20, 20)
        body_layout.setSpacing(14)

        # Export info summary
        self.info_label = QLabel("")
        self.info_label.setWordWrap(True)
        self.info_label.setStyleSheet(
            f"color: {T.TEXT_SECONDARY}; font-size: 11px;"
            f" background-color: {T.BG_HOVER}; border-radius: {T.RADIUS_MD}px;"
            f" padding: 8px 12px; border: 1px solid {T.BORDER_SUBTLE};"
        )
        body_layout.addWidget(self.info_label)

        # Quality row
        quality_row = QHBoxLayout()
        quality_row.addWidget(self._section_label("Quality"))
        quality_row.addStretch()
        self.quality_combo = QComboBox()
        self.quality_combo.addItem("Source Quality", "source")
        self.quality_combo.addItem("1080p", "1080p")
        self.quality_combo.setFixedHeight(T.CONTROL_HEIGHT_SM)
        self.quality_combo.setFixedWidth(160)
        quality_row.addWidget(self.quality_combo)
        body_layout.addLayout(quality_row)

        body_layout.addWidget(self._divider())

        # Output path
        body_layout.addWidget(self._section_label("Output File"))
        path_row = QHBoxLayout()
        self.path_edit = QLineEdit()
        self.path_edit.setFixedHeight(T.CONTROL_HEIGHT_SM)
        self.path_edit.setPlaceholderText("Choose output path…")
        self.browse_button = QPushButton("Browse")
        self.browse_button.setFixedSize(72, T.CONTROL_HEIGHT_SM)
        self.browse_button.clicked.connect(self._browse)
        path_row.addWidget(self.path_edit, stretch=1)
        path_row.addWidget(self.browse_button)
        body_layout.addLayout(path_row)

        body_layout.addWidget(self._divider())

        # Progress
        self.status_label = QLabel("")
        self.status_label.setWordWrap(True)
        self.status_label.setStyleSheet(f"color: {T.TEXT_SECONDARY}; font-size: 11px;")
        body_layout.addWidget(self.status_label)

        self.progress_bar = QProgressBar()
        self.progress_bar.setRange(0, 100)
        self.progress_bar.setValue(0)
        self.progress_bar.setFixedHeight(4)
        self.progress_bar.setTextVisible(False)
        body_layout.addWidget(self.progress_bar)

        body_layout.addStretch()
        outer.addWidget(body, stretch=1)

        # Footer buttons
        footer = QWidget()
        footer.setFixedHeight(54)
        footer.setStyleSheet(
            f"background-color: {T.BG_SURFACE}; border-top: 1px solid {T.BORDER_SUBTLE};"
        )
        footer_layout = QHBoxLayout(footer)
        footer_layout.setContentsMargins(20, 0, 20, 0)
        footer_layout.setSpacing(10)

        self.cancel_button = QPushButton("Cancel")
        self.cancel_button.setFixedHeight(T.CONTROL_HEIGHT_SM)
        self.cancel_button.clicked.connect(self._on_cancel_clicked)
        footer_layout.addWidget(self.cancel_button)

        footer_layout.addStretch()

        self.done_button = QPushButton("Done")
        self.done_button.setFixedHeight(T.CONTROL_HEIGHT_SM)
        self.done_button.setFixedWidth(90)
        self.done_button.setStyleSheet(
            f"QPushButton {{ background-color: {T.SUCCESS}; border: 1px solid {T.SUCCESS};"
            f" color: {T.TEXT_ON_ACCENT}; font-weight: 600; border-radius: {T.RADIUS_SM}px; }}"
            f"QPushButton:hover {{ background-color: {T.SUCCESS_HOVER}; }}"
        )
        self.done_button.clicked.connect(self.accept)
        self.done_button.hide()
        footer_layout.addWidget(self.done_button)

        self.export_button = QPushButton("Export")
        self.export_button.setFixedHeight(T.CONTROL_HEIGHT_SM)
        self.export_button.setFixedWidth(90)
        self.export_button.setStyleSheet(
            f"QPushButton {{ background-color: {T.ACCENT}; border: 1px solid {T.ACCENT};"
            f" color: {T.TEXT_ON_ACCENT}; font-weight: 600; border-radius: {T.RADIUS_SM}px; }}"
            f"QPushButton:hover {{ background-color: {T.ACCENT_HOVER}; }}"
            f"QPushButton:disabled {{ background-color: {T.BG_HOVER};"
            f" border-color: {T.BORDER_SUBTLE}; color: {T.TEXT_DISABLED}; }}"
        )
        self.export_button.clicked.connect(self.export_requested.emit)
        footer_layout.addWidget(self.export_button)

        outer.addWidget(footer)

    def _on_cancel_clicked(self):
        if self._busy:
            self.cancel_requested.emit()
            return
        self.reject()

    def _browse(self):
        path, _ = QFileDialog.getSaveFileName(
            self, "Export Video", "", "MP4 Files (*.mp4);;All Files (*)"
        )
        if path:
            self.path_edit.setText(path)

    def set_info(self, start_time, end_time):
        duration = max(0.0, end_time - start_time)
        self.info_label.setText(
            f"Start: {start_time:.3f} s  ·  End: {end_time:.3f} s  ·  Duration: {duration:.3f} s"
        )

    def set_status(self, text):
        self.status_label.setText(text)

    def set_progress(self, percent):
        self.progress_bar.setValue(int(percent))

    def set_busy(self, busy):
        self._busy = bool(busy)
        self._terminal = False
        self._set_progress_error(False)
        self.export_button.setEnabled(not busy)
        self.quality_combo.setEnabled(not busy)
        self.path_edit.setEnabled(not busy)
        self.browse_button.setEnabled(not busy)
        self.cancel_button.setEnabled(True)
        self.cancel_button.show()
        self.done_button.hide()
        self.export_button.show()

    def set_done_mode(self, done):
        self._busy = False
        self._terminal = bool(done)
        self._set_progress_error(False)
        self.done_button.setVisible(done)
        if done:
            self.done_button.setText("Done")
            self.export_button.hide()
            self.cancel_button.hide()
        else:
            self.export_button.show()
            self.cancel_button.show()

    def set_success_mode(self, message="Export successful."):
        self._busy = False
        self._terminal = True
        self._set_progress_error(False)
        self.set_progress(100)
        self.set_status(message)
        self.status_label.setStyleSheet(f"color: {T.SUCCESS}; font-size: 11px;")
        self.progress_bar.setStyleSheet(
            f"QProgressBar {{ background: {T.BG_HOVER}; border: none; }}"
            f"QProgressBar::chunk {{ background: {T.SUCCESS}; }}"
        )
        self.export_button.hide()
        self.cancel_button.hide()
        self.done_button.setText("Done")
        self.done_button.show()
        self.updateGeometry()
        self.repaint()

    def set_cancelling_mode(self):
        self._busy = True
        self._terminal = False
        self.set_status("Cancelling export...")
        self.export_button.setEnabled(False)
        self.quality_combo.setEnabled(False)
        self.path_edit.setEnabled(False)
        self.browse_button.setEnabled(False)
        self.cancel_button.setEnabled(False)
        self.cancel_button.show()
        self.done_button.hide()

    def set_cancelled_mode(self, message="Export cancelled."):
        self._busy = False
        self._terminal = True
        self._set_progress_error(False)
        self.set_status(message)
        self.export_button.hide()
        self.cancel_button.hide()
        self.done_button.setText("Close")
        self.done_button.show()

    def set_error_mode(self, message):
        self._busy = False
        self._terminal = True
        self.set_status(message)
        self.set_progress(0)
        self._set_progress_error(True)
        self.export_button.hide()
        self.cancel_button.hide()
        self.done_button.setText("Close")
        self.done_button.show()

    def _set_progress_error(self, error):
        if not self._progress_style:
            self._progress_style = self.progress_bar.styleSheet()
        if error:
            self.progress_bar.setStyleSheet(
                f"QProgressBar {{ background: {T.BG_HOVER}; border: none; }}"
                f"QProgressBar::chunk {{ background: {T.ERROR}; }}"
            )
            self.status_label.setStyleSheet(f"color: {T.ERROR}; font-size: 11px;")
        else:
            self.progress_bar.setStyleSheet(self._progress_style)
            self.status_label.setStyleSheet(f"color: {T.TEXT_SECONDARY}; font-size: 11px;")

    def reject(self):
        if self._busy:
            self.cancel_requested.emit()
            return
        super().reject()

    def closeEvent(self, event):
        if self._busy:
            self.cancel_requested.emit()
            event.ignore()
            return
        super().closeEvent(event)
