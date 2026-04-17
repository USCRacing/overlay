"""
RPM Gauge overlay widget.

Redesigned for a clean, minimal motorsport look:
- Single sweeping arc (green → yellow → red gradient via colour stops)
- Large tabular RPM readout below the arc
- Thin neutral track arc as context
- No tick labels; just rpm value + "RPM" unit
- Fully configurable max_rpm
"""

import math

from PyQt6.QtCore import Qt, QPropertyAnimation, QEasingCurve, pyqtProperty
from PyQt6.QtGui import (
    QPainter, QColor, QPen, QBrush, QFont, QConicalGradient, QLinearGradient,
)
from PyQt6.QtWidgets import QWidget

import utils.theme as T


class RpmGauge(QWidget):
    _START_DEG = 220   # degrees (Qt convention: counter-clockwise from 3 o'clock)
    _SPAN_DEG  = -260  # negative = clockwise sweep

    def __init__(self, parent=None):
        super().__init__(parent)
        self._rpm = 0.0
        self._target_rpm = 0.0
        self._max_rpm = 15000
        self._background_color = QColor(235, 235, 235)
        self._background_opacity = 0.35

        self._animation = QPropertyAnimation(self, b"rpmValue")
        self._animation.setDuration(80)
        self._animation.setEasingCurve(QEasingCurve.Type.OutQuad)

        self.setFixedSize(180, 130)

    # ---------------------------------------------------------------- Property
    @pyqtProperty(float)
    def rpmValue(self):
        return self._rpm

    @rpmValue.setter
    def rpmValue(self, value):
        self._rpm = value
        self.update()

    # Keep the old rpm property for backward compat
    def get_rpm(self):
        return self._rpm

    def set_rpm_property(self, value):
        self._rpm = value
        self.update()

    rpm = property(get_rpm, set_rpm_property)

    # ---------------------------------------------------------------- Public
    def set_rpm(self, value):
        self._target_rpm = max(0.0, min(float(value), self._max_rpm))
        self._animation.stop()
        self._animation.setStartValue(self._rpm)
        self._animation.setEndValue(self._target_rpm)
        self._animation.start()

    def set_background(self, color, opacity):
        self._background_color = color
        self._background_opacity = max(0.0, min(1.0, opacity))
        self.update()

    def set_max_rpm(self, value):
        self._max_rpm = max(1000, int(value))
        self.update()

    # ---------------------------------------------------------------- Paint
    def paintEvent(self, a0):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)

        w, h = self.width(), self.height()

        # Background card
        bg = QColor(self._background_color)
        bg.setAlpha(int(255 * self._background_opacity))
        border_alpha = max(0, int(60 * self._background_opacity))
        painter.setBrush(QBrush(bg))
        painter.setPen(QPen(QColor(255, 255, 255, border_alpha), 1))
        painter.drawRoundedRect(self.rect().adjusted(1, 1, -1, -1), T.RADIUS_MD, T.RADIUS_MD)

        cx = w // 2
        # Arc center sits above the middle so the bottom half shows the readout
        cy = int(h * 0.72)
        radius = min(cx, cy) - 12

        self._draw_arc(painter, cx, cy, radius)
        self._draw_readout(painter, cx, cy, radius)

    def _rpm_to_angle(self, rpm: float) -> float:
        """Qt arc: start angle in 1/16 degrees, span negative = clockwise."""
        ratio = max(0.0, min(1.0, rpm / self._max_rpm))
        return self._START_DEG + ratio * self._SPAN_DEG

    def _draw_arc(self, painter: QPainter, cx: int, cy: int, radius: int):
        arc_r = radius - 10
        rect = (cx - arc_r, cy - arc_r, arc_r * 2, arc_r * 2)

        track_width = 8
        fill_width  = 8

        # --- Track (neutral background arc) ---
        track_pen = QPen(QColor(255, 255, 255, 28), track_width)
        track_pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        painter.setPen(track_pen)
        painter.drawArc(
            int(rect[0]), int(rect[1]), int(rect[2]), int(rect[3]),
            int(self._START_DEG * 16),
            int(self._SPAN_DEG * 16),
        )

        # --- Fill arc: colour-coded by zone ---
        ratio = max(0.0, min(1.0, self._rpm / self._max_rpm))
        if ratio <= 0:
            return

        # Determine fill colour from zone
        if ratio < 0.55:
            fill_color = QColor(T.RPM_ZONE_SAFE)
        elif ratio < 0.80:
            # interpolate green → amber
            t = (ratio - 0.55) / 0.25
            r = int(62  + t * (245 - 62))
            g = int(207 + t * (166 - 207))
            b = int(142 + t * (35  - 142))
            fill_color = QColor(r, g, b)
        elif ratio < 0.93:
            # interpolate amber → orange
            t = (ratio - 0.80) / 0.13
            r = int(245 + t * (255 - 245))
            g = int(166 + t * (107 - 166))
            b = int(35  + t * (53  - 35))
            fill_color = QColor(r, g, b)
        else:
            fill_color = QColor(T.RPM_ZONE_LIMIT)

        fill_pen = QPen(fill_color, fill_width)
        fill_pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        painter.setPen(fill_pen)
        span = int(self._SPAN_DEG * ratio * 16)
        painter.drawArc(
            int(rect[0]), int(rect[1]), int(rect[2]), int(rect[3]),
            int(self._START_DEG * 16),
            span,
        )

        # --- Tip glow dot at current position ---
        tip_angle_deg = self._rpm_to_angle(self._rpm)
        tip_angle_rad = math.radians(tip_angle_deg)
        tip_x = cx + arc_r * math.cos(tip_angle_rad)
        tip_y = cy - arc_r * math.sin(tip_angle_rad)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QBrush(fill_color))
        painter.drawEllipse(
            int(tip_x - fill_width / 2 - 1), int(tip_y - fill_width / 2 - 1),
            fill_width + 2, fill_width + 2,
        )

    def _draw_readout(self, painter: QPainter, cx: int, cy: int, radius: int):
        # Large RPM value
        rpm_str = f"{int(self._rpm):,}"
        f_big = QFont(["Inter", "SF Pro Display", "Helvetica Neue", "Arial"])
        f_big.setPointSize(20)
        f_big.setWeight(QFont.Weight.Bold)
        painter.setFont(f_big)
        painter.setPen(QPen(QColor(T.TEXT_PRIMARY)))

        fm = painter.fontMetrics()
        text_w = fm.horizontalAdvance(rpm_str)
        # Position below arc centre
        readout_y = cy + 24
        painter.drawText(cx - text_w // 2, readout_y, rpm_str)

        # "RPM" unit label
        f_small = QFont(["Inter", "SF Pro Display", "Helvetica Neue", "Arial"])
        f_small.setPointSize(8)
        f_small.setWeight(QFont.Weight.Normal)
        painter.setFont(f_small)
        painter.setPen(QPen(QColor(T.TEXT_MUTED)))
        fm2 = painter.fontMetrics()
        unit_w = fm2.horizontalAdvance("RPM")
        painter.drawText(cx - unit_w // 2, readout_y + 14, "RPM")

    def sizeHint(self):
        return self.minimumSize()

    def heightForWidth(self, a0):
        return int(a0 * 0.72)
