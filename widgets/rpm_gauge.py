from PyQt6.QtWidgets import QWidget
from PyQt6.QtCore import Qt, QTimer, QPropertyAnimation, QEasingCurve, pyqtProperty
from PyQt6.QtGui import QPainter, QColor, QPen, QBrush, QFont, QPainterPath
import math


class RpmGauge(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self._rpm = 0
        self._target_rpm = 0
        self._max_rpm = 15000
        self._start_angle = 225
        self._span_angle = -270
        self._background_color = QColor(235, 235, 235)
        self._background_opacity = 0.35
        self._animation = QPropertyAnimation(self, b"rpmValue")
        self._animation.setDuration(100)
        self._animation.setEasingCurve(QEasingCurve.Type.Linear)
        self.setFixedSize(180, 120)

    def get_rpm(self):
        return self._rpm

    def set_rpm_property(self, value):
        self._rpm = value
        self.update()

    rpm = property(get_rpm, set_rpm_property)

    @pyqtProperty(float)
    def rpmValue(self):
        return self._rpm

    @rpmValue.setter
    def rpmValue(self, value):
        self._rpm = value
        self.update()

    def set_rpm(self, value):
        self._target_rpm = max(0, min(value, self._max_rpm))
        self._animation.stop()
        self._animation.setStartValue(self._rpm)
        self._animation.setEndValue(self._target_rpm)
        self._animation.start()

    def set_background(self, color, opacity):
        self._background_color = color
        self._background_opacity = max(0.0, min(1.0, opacity))
        self.update()

    def paintEvent(self, a0):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)

        width = self.width()
        height = self.height()
        size = min(width, height * 2)
        center_x = width // 2
        center_y = height - 8
        radius = size // 2 - 18

        if radius < 50:
            radius = 50

        bg = QColor(self._background_color)
        bg.setAlpha(int(255 * self._background_opacity))
        painter.setBrush(bg)
        border_alpha = int(80 * self._background_opacity)
        painter.setPen(QPen(QColor(255, 255, 255, border_alpha), 1))
        painter.drawRoundedRect(self.rect().adjusted(1, 1, -1, -1), 8, 8)

        self._draw_zones(painter, center_x, center_y, radius)
        self._draw_ticks(painter, center_x, center_y, radius)
        self._draw_needle(painter, center_x, center_y, radius)
        self._draw_readout(painter, center_x, center_y, radius)

    def _draw_zones(self, painter, cx, cy, radius):
        zones = [
            (0, 3000, "#3498db"),
            (3000, 6000, "#2ecc71"),
            (6000, 9000, "#f1c40f"),
            (9000, 15000, "#e74c3c"),
        ]

        arc_radius = radius - 15
        pen_width = 15

        for start_rpm, end_rpm, color in zones:
            start_angle = self._rpm_to_angle(start_rpm)
            end_angle = self._rpm_to_angle(end_rpm)
            span = end_angle - start_angle

            pen = QPen(QColor(color), pen_width)
            pen.setCapStyle(Qt.PenCapStyle.FlatCap)
            painter.setPen(pen)

            rect = (cx - arc_radius, cy - arc_radius, arc_radius * 2, arc_radius * 2)
            painter.drawArc(
                int(rect[0]),
                int(rect[1]),
                int(rect[2]),
                int(rect[3]),
                int(start_angle * 16),
                int(span * 16),
            )

    def _rpm_to_angle(self, rpm):
        ratio = rpm / self._max_rpm
        return self._start_angle + ratio * self._span_angle

    def _draw_ticks(self, painter, cx, cy, radius):
        pen = QPen(QColor("#ffffff"), 2)
        painter.setPen(pen)

        font = QFont("Avenir Next", 8)
        painter.setFont(font)

        for rpm in range(0, self._max_rpm + 1, 1000):
            angle = self._rpm_to_angle(rpm)
            angle_rad = math.radians(angle)

            if rpm % 3000 == 0:
                inner_r = radius - 45
                outer_r = radius - 30
                pen.setWidth(2)
            else:
                inner_r = radius - 40
                outer_r = radius - 30
                pen.setWidth(1)

            painter.setPen(pen)

            x1 = cx + inner_r * math.cos(angle_rad)
            y1 = cy - inner_r * math.sin(angle_rad)
            x2 = cx + outer_r * math.cos(angle_rad)
            y2 = cy - outer_r * math.sin(angle_rad)

            painter.drawLine(int(x1), int(y1), int(x2), int(y2))

            if rpm % 3000 == 0:
                label_r = radius - 40
                label_x = cx + label_r * math.cos(angle_rad)
                label_y = cy - label_r * math.sin(angle_rad)

                painter.setPen(QPen(QColor("#ffffff")))
                text = str(rpm // 1000)
                fm = painter.fontMetrics()
                text_width = fm.horizontalAdvance(text)
                text_height = fm.height()
                painter.drawText(
                    int(label_x - text_width // 2),
                    int(label_y + text_height // 4),
                    text,
                )

    def _draw_needle(self, painter, cx, cy, radius):
        angle = self._rpm_to_angle(self._rpm)
        angle_rad = math.radians(angle)

        needle_length = radius - 35

        tip_x = cx + needle_length * math.cos(angle_rad)
        tip_y = cy - needle_length * math.sin(angle_rad)

        path = QPainterPath()
        path.moveTo(cx, cy)
        path.lineTo(tip_x, tip_y)

        pen = QPen(QColor("#ffffff"), 4)
        pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        painter.setPen(pen)
        painter.drawLine(cx, cy, int(tip_x), int(tip_y))

        red_length = needle_length * 0.3
        red_tip_x = cx + red_length * math.cos(angle_rad)
        red_tip_y = cy - red_length * math.sin(angle_rad)

        pen = QPen(QColor("#e74c3c"), 4)
        pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        painter.setPen(pen)
        painter.drawLine(int(red_tip_x), int(red_tip_y), int(tip_x), int(tip_y))

        painter.setBrush(QBrush(QColor("#333333")))
        painter.setPen(QPen(QColor("#555555"), 2))
        painter.drawEllipse(cx - 8, cy - 8, 16, 16)

    def _draw_readout(self, painter, cx, cy, radius):
        font = QFont("Avenir Next", 16, QFont.Weight.DemiBold)
        painter.setFont(font)
        painter.setPen(QPen(QColor("#ffffff")))

        text = f"{int(self._rpm)}"
        fm = painter.fontMetrics()
        text_width = fm.horizontalAdvance(text)

        readout_y = cy + 25
        painter.drawText(cx - text_width // 2, readout_y, text)

        font_small = QFont("Avenir Next", 10)
        painter.setFont(font_small)
        label = "RPM"
        fm_small = painter.fontMetrics()
        label_width = fm_small.horizontalAdvance(label)
        painter.drawText(cx - label_width // 2, readout_y + 18, label)

    def sizeHint(self):
        return self.minimumSize()

    def heightForWidth(self, a0):
        return a0 // 2
