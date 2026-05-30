from PyQt6.QtWidgets import QWidget
from PyQt6.QtGui import QPainter, QColor, QPen, QBrush, QFont
from PyQt6.QtCore import Qt

import utils.theme as T


class TextOverlay(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self._value = None
        self._format = "{value}"
        self._text_color = QColor(T.TEXT_PRIMARY)
        self._font_size = 16
        self._background_color = QColor(235, 235, 235)
        self._background_opacity = 0.35
        self.setFixedSize(200, 52)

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

    def _formatted_text(self) -> str:
        if self._value is None:
            return "--"
        try:
            return self._format.format(value=self._value)
        except (ValueError, KeyError):
            return str(self._value)

    def paintEvent(self, a0):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)

        # Card background
        bg = QColor(self._background_color)
        bg.setAlpha(int(255 * self._background_opacity))
        border_alpha = max(0, int(50 * self._background_opacity))
        painter.setBrush(QBrush(bg))
        painter.setPen(QPen(QColor(255, 255, 255, border_alpha), 1))
        painter.drawRoundedRect(
            self.rect().adjusted(1, 1, -1, -1),
            T.RADIUS_MD,
            T.RADIUS_MD,
        )

        # Value text
        f = QFont(["Inter", "SF Pro Display", "Helvetica Neue", "Arial"])
        f.setPointSize(self._font_size)
        f.setWeight(QFont.Weight.DemiBold)
        painter.setFont(f)
        painter.setPen(QPen(self._text_color))
        painter.drawText(self.rect(), Qt.AlignmentFlag.AlignCenter, self._formatted_text())
