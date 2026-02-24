from PyQt6.QtWidgets import QWidget
from PyQt6.QtCore import Qt
from PyQt6.QtGui import QPainter, QColor, QPen, QBrush, QLinearGradient, QFont


class PedalBar(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self._throttle = 0
        self._brake = 0
        self._bar_height = 140
        self._bar_width = 30
        self._gap = 8
        self.setFixedSize(90, 190)
        self.setStyleSheet("background-color: rgba(235, 235, 235, 90);")

    def set_throttle(self, value):
        self._throttle = max(0, min(100, value))
        self.update()

    def set_brake(self, value):
        self._brake = max(0, min(100, value))
        self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)

        painter.fillRect(self.rect(), QColor(235, 235, 235, 90))

        total_width = self._bar_width * 2 + self._gap
        start_x = (self.width() - total_width) // 2
        start_y = (self.height() - self._bar_height) // 2 + 20

        self._draw_bar(painter, start_x, start_y, self._throttle, True)
        self._draw_bar(
            painter, start_x + self._bar_width + self._gap, start_y, self._brake, False
        )

        self._draw_labels(painter, start_x, start_y)

    def _draw_bar(self, painter, x, y, value, is_throttle):
        painter.setPen(QPen(QColor("#333333"), 2))
        painter.setBrush(QBrush(QColor("#222222")))
        painter.drawRoundedRect(x, y, self._bar_width, self._bar_height, 5, 5)

        if value > 0:
            fill_height = int(self._bar_height * value / 100)
            fill_y = y + self._bar_height - fill_height

            gradient = QLinearGradient(x, y + self._bar_height, x, y)
            if is_throttle:
                gradient.setColorAt(0, QColor("#1a5f1a"))
                gradient.setColorAt(1, QColor("#2ecc71"))
            else:
                gradient.setColorAt(0, QColor("#5f1a1a"))
                gradient.setColorAt(1, QColor("#e74c3c"))

            painter.setBrush(QBrush(gradient))
            painter.setPen(Qt.PenStyle.NoPen)
            painter.drawRoundedRect(
                x + 2, fill_y, self._bar_width - 4, fill_height - 2, 3, 3
            )

        font = QFont("Arial", 10, QFont.Weight.Bold)
        painter.setFont(font)
        painter.setPen(QPen(QColor("#ffffff")))

        text = f"{int(value)}%"
        fm = painter.fontMetrics()
        text_width = fm.horizontalAdvance(text)
        text_height = fm.height()

        text_y = y + self._bar_height // 2 + text_height // 4
        painter.drawText(x + (self._bar_width - text_width) // 2, text_y, text)

    def _draw_labels(self, painter, x, y):
        font = QFont("Arial", 12, QFont.Weight.Bold)
        painter.setFont(font)
        painter.setPen(QPen(QColor("#ffffff")))

        throttle_x = x + self._bar_width // 2
        brake_x = x + self._bar_width + self._gap + self._bar_width // 2
        label_y = y - 5

        fm = painter.fontMetrics()

        t_width = fm.horizontalAdvance("T")
        painter.drawText(throttle_x - t_width // 2, label_y, "T")

        b_width = fm.horizontalAdvance("B")
        painter.drawText(brake_x - b_width // 2, label_y, "B")

    def sizeHint(self):
        return self.minimumSize()
