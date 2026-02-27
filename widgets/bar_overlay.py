from PyQt6.QtWidgets import QWidget
from PyQt6.QtGui import QPainter, QColor, QPen, QBrush, QFont
from PyQt6.QtCore import Qt


class BarOverlay(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self._value = 0.0
        self._min_value = 0.0
        self._max_value = 100.0
        self._orientation = "vertical"
        self._label = ""
        self._show_value = True
        self._value_format = "{value:.0f}%"
        self._bar_color = QColor("#2ecc71")
        self._background_color = QColor(235, 235, 235)
        self._background_opacity = 0.35
        self._custom_size = False
        self._default_vertical_size = (90, 110)
        self._default_horizontal_size = (200, 60)
        self.setFixedSize(*self._default_vertical_size)

    def set_value(self, value):
        self._value = value if value is not None else 0.0
        self.update()

    def set_range(self, min_value, max_value):
        self._min_value = min_value
        self._max_value = max_value
        self.update()

    def set_orientation(self, orientation):
        if orientation in ("vertical", "horizontal"):
            self._orientation = orientation
            if not self._custom_size:
                if orientation == "horizontal":
                    self.setFixedSize(*self._default_horizontal_size)
                else:
                    self.setFixedSize(*self._default_vertical_size)
            self.update()

    def set_size(self, width, height):
        width = max(40, int(width))
        height = max(30, int(height))
        self._custom_size = True
        self.setFixedSize(width, height)
        self.update()

    def set_label(self, label):
        self._label = label
        self.update()

    def set_show_value(self, show):
        self._show_value = show
        self.update()

    def set_value_format(self, fmt):
        self._value_format = fmt if fmt else "{value}"
        self.update()

    def set_color(self, color):
        self._bar_color = color
        self.update()

    def set_background(self, color, opacity):
        self._background_color = color
        self._background_opacity = max(0.0, min(1.0, opacity))
        self.update()

    def _normalized_value(self):
        if self._max_value == self._min_value:
            return 0.0
        return max(
            0.0,
            min(
                1.0,
                (self._value - self._min_value) / (self._max_value - self._min_value),
            ),
        )

    def _format_value(self):
        try:
            return self._value_format.format(value=self._value)
        except (ValueError, KeyError):
            return str(self._value)

    def paintEvent(self, a0):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)

        bg = QColor(self._background_color)
        bg.setAlpha(int(255 * self._background_opacity))
        painter.setBrush(bg)
        border_alpha = int(80 * self._background_opacity)
        painter.setPen(QPen(QColor(255, 255, 255, border_alpha), 1))
        painter.drawRoundedRect(self.rect().adjusted(1, 1, -1, -1), 8, 8)

        margin = 8
        label_height = 16 if self._label else 0
        bar_rect = self.rect().adjusted(margin, margin + label_height, -margin, -margin)

        painter.setPen(QPen(QColor("#333333"), 1))
        painter.setBrush(QBrush(QColor(0, 0, 0, 0)))
        painter.drawRoundedRect(bar_rect, 4, 4)

        ratio = self._normalized_value()

        painter.setBrush(QBrush(self._bar_color))
        painter.setPen(Qt.PenStyle.NoPen)

        if self._orientation == "vertical":
            fill_height = int(bar_rect.height() * ratio)
            if fill_height > 0:
                fill_rect = bar_rect.adjusted(
                    1, bar_rect.height() - fill_height + 1, -1, -1
                )
                painter.drawRoundedRect(fill_rect, 4, 4)
        else:
            fill_width = int(bar_rect.width() * ratio)
            if fill_width > 0:
                fill_rect = bar_rect.adjusted(
                    1, 1, -(bar_rect.width() - fill_width + 1), -1
                )
                painter.drawRoundedRect(fill_rect, 4, 4)

        painter.setPen(QPen(QColor("#ffffff")))
        if self._label:
            painter.setFont(QFont("Avenir Next", 10, QFont.Weight.DemiBold))
            painter.drawText(
                self.rect().adjusted(0, 4, 0, 0),
                Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignTop,
                self._label,
            )

        if self._show_value:
            painter.setFont(QFont("Avenir Next", 10, QFont.Weight.DemiBold))
            painter.drawText(
                bar_rect,
                Qt.AlignmentFlag.AlignCenter,
                self._format_value(),
            )
