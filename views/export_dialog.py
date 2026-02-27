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
)
from PyQt6.QtCore import pyqtSignal


class ExportDialog(QDialog):
    export_requested = pyqtSignal()
    cancel_requested = pyqtSignal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Export Video")
        self.setModal(True)
        self._setup_ui()

    def _setup_ui(self):
        layout = QVBoxLayout(self)
        layout.setSpacing(10)

        quality_layout = QHBoxLayout()
        quality_label = QLabel("Quality")
        self.quality_combo = QComboBox()
        self.quality_combo.addItem("Source", "source")
        self.quality_combo.addItem("1080p", "1080p")
        quality_layout.addWidget(quality_label)
        quality_layout.addWidget(self.quality_combo)
        layout.addLayout(quality_layout)

        path_layout = QHBoxLayout()
        path_label = QLabel("Output")
        self.path_edit = QLineEdit()
        browse_button = QPushButton("Browse")
        browse_button.clicked.connect(self._browse)
        path_layout.addWidget(path_label)
        path_layout.addWidget(self.path_edit, stretch=1)
        path_layout.addWidget(browse_button)
        layout.addLayout(path_layout)

        self.info_label = QLabel("")
        self.info_label.setWordWrap(True)
        layout.addWidget(self.info_label)

        self.status_label = QLabel("")
        self.status_label.setWordWrap(True)
        layout.addWidget(self.status_label)

        self.progress_bar = QProgressBar()
        self.progress_bar.setRange(0, 100)
        self.progress_bar.setValue(0)
        layout.addWidget(self.progress_bar)

        buttons_layout = QHBoxLayout()
        self.cancel_button = QPushButton("Cancel")
        self.cancel_button.clicked.connect(self.cancel_requested.emit)
        self.export_button = QPushButton("Export")
        self.export_button.clicked.connect(self.export_requested.emit)
        self.done_button = QPushButton("Done")
        self.done_button.clicked.connect(self.accept)
        self.done_button.hide()
        buttons_layout.addWidget(self.cancel_button)
        buttons_layout.addStretch()
        buttons_layout.addWidget(self.export_button)
        buttons_layout.addWidget(self.done_button)
        layout.addLayout(buttons_layout)

    def _browse(self):
        path, _ = QFileDialog.getSaveFileName(
            self, "Export Video", "", "MP4 Files (*.mp4);;All Files (*)"
        )
        if path:
            self.path_edit.setText(path)

    def set_info(self, start_time, end_time):
        duration = max(0.0, end_time - start_time)
        self.info_label.setText(
            f"Start: {start_time:.3f}s  End: {end_time:.3f}s  Duration: {duration:.3f}s"
        )

    def set_status(self, text):
        self.status_label.setText(text)

    def set_progress(self, percent):
        self.progress_bar.setValue(int(percent))

    def set_busy(self, busy):
        self.export_button.setEnabled(not busy)
        self.quality_combo.setEnabled(not busy)
        self.path_edit.setEnabled(not busy)
        self.cancel_button.setEnabled(True)

    def set_done_mode(self, done):
        self.done_button.setVisible(done)
        if done:
            self.export_button.hide()
            self.cancel_button.hide()
        else:
            self.export_button.show()
            self.cancel_button.show()
