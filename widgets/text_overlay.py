from PyQt6.QtWidgets import QWidget
from PyQt6.QtGui import QPainter, QColor, QFont
from PyQt6.QtCore import Qt


class TextOverlay(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self._value = None
        self._format = "{value}"
        self._text_color = QColor("#ffffff")
        self._font_size = 18
        self._background_color = QColor(235, 235, 235)
        self._background_opacity = 0.35
        self.setFixedSize(220, 60)

    def set_value(self, value):
        self._value = value
        self.update()

    def set_format(self, fmt):
        self._format = fmt if fmt else "{value}"
        self.update()

    def set_text_color(self, color):
        self._text_color = color
        self.update()

    def set_font_size(self, size):
        self._font_size = max(8, int(size))
        self.update()

    def set_background(self, color, opacity):
        self._background_color = color
        self._background_opacity = max(0.0, min(1.0, opacity))
        self.update()

    def _formatted_text(self):
        if self._value is None:
            return "--"
        try:
            return self._format.format(value=self._value)
        except (ValueError, KeyError):
            return str(self._value)

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)

        bg = QColor(self._background_color)
        bg.setAlpha(int(255 * self._background_opacity))
        painter.setBrush(bg)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.drawRoundedRect(self.rect(), 6, 6)

        painter.setPen(self._text_color)
        painter.setFont(QFont("Arial", self._font_size, QFont.Weight.Bold))
        painter.drawText(
            self.rect(), Qt.AlignmentFlag.AlignCenter, self._formatted_text()
        )
