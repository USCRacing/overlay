"""
Bar Overlay widget.

Redesigned with a flat, minimal style:
- Dark translucent card
- Thin track + filled bar with rounded ends
- Compact label above, optional value inside the bar
- Consistent with the RPM gauge visual language
"""

import math

from PyQt6.QtWidgets import QWidget
from PyQt6.QtGui import QPainter, QColor, QPen, QBrush, QFont
from PyQt6.QtCore import Qt, QRectF

import utils.theme as T


class BarOverlay(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self._value = 0.0
        self._min_value = 0.0
        self._max_value = 100.0
        self._orientation = "vertical"
        self._label = ""
        self._show_value = True
        self._value_format = "{value:.0f}"
        self._bar_color = QColor(T.RPM_ZONE_SAFE)
        self._background_color = QColor(235, 235, 235)
        self._background_opacity = 0.35
        self._custom_size = False
        self._default_vertical_size = (60, 130)
        self._default_horizontal_size = (200, 52)
        self.setFixedSize(*self._default_vertical_size)

    # ---------------------------------------------------------------- Setters
    def set_value(self, value):
        self._value = self._safe_float(value)
        self.update()

    def set_range(self, min_value, max_value):
        min_value = self._safe_float(min_value)
        max_value = self._safe_float(max_value)
        if not math.isfinite(min_value):
            min_value = 0.0
        if not math.isfinite(max_value):
            max_value = min_value + 1.0
        if max_value < min_value:
            min_value, max_value = max_value, min_value
        elif max_value == min_value:
            max_value = min_value + 1.0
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

    # ---------------------------------------------------------------- Internal
    def _normalized_value(self) -> float:
        if not (
            math.isfinite(self._value)
            and math.isfinite(self._min_value)
            and math.isfinite(self._max_value)
        ):
            return 0.0
        if self._max_value == self._min_value:
            return 0.0
        return max(
            0.0, min(1.0, (self._value - self._min_value) / (self._max_value - self._min_value))
        )

    def _format_value(self) -> str:
        if not math.isfinite(self._value):
            return "--"
        try:
            return self._value_format.format(value=self._value)
        except (AttributeError, IndexError, KeyError, TypeError, ValueError):
            return "--"

    @staticmethod
    def _safe_float(value):
        try:
            return float(value)
        except (TypeError, ValueError):
            return math.nan

    # ---------------------------------------------------------------- Paint
    def paintEvent(self, a0):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)

        w, h = self.width(), self.height()

        # Background card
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

        pad_x = 8
        pad_y = 6

        # Label at top
        label_h = 0
        if self._label:
            f_label = QFont(["Inter", "Helvetica Neue", "Arial"])
            f_label.setPointSize(8)
            f_label.setWeight(QFont.Weight.Medium)
            painter.setFont(f_label)
            painter.setPen(QPen(QColor(T.TEXT_MUTED)))
            label_rect = QRectF(pad_x, pad_y, w - 2 * pad_x, 14)
            painter.drawText(
                label_rect,
                Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignTop,
                self._label.upper(),
            )
            label_h = 16

        ratio = self._normalized_value()

        if self._orientation == "vertical":
            track_w = max(12, w - 2 * pad_x)
            track_x = pad_x
            track_y = pad_y + label_h
            track_h = h - track_y - pad_y
            track_r = T.RADIUS_SM + 1
            track_rect = QRectF(track_x, track_y, track_w, track_h)

            # Track
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QBrush(QColor(255, 255, 255, 25)))
            painter.drawRoundedRect(track_rect, track_r, track_r)

            # Fill (from bottom)
            fill_h = max(0.0, track_h * ratio)
            if fill_h > 0.5:
                fill_rect = QRectF(track_x, track_y + track_h - fill_h, track_w, fill_h)
                painter.setBrush(QBrush(self._bar_color))
                painter.drawRoundedRect(fill_rect, track_r, track_r)

            # Value text centred in bar
            if self._show_value:
                f_val = QFont(["Inter", "Helvetica Neue", "Arial"])
                f_val.setPointSize(9)
                f_val.setWeight(QFont.Weight.DemiBold)
                painter.setFont(f_val)
                painter.setPen(QPen(QColor(T.TEXT_PRIMARY)))
                painter.drawText(
                    track_rect.toRect(),
                    Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignBottom,
                    self._format_value(),
                )

        else:  # horizontal
            track_h2 = 14
            track_x = pad_x
            track_y = (h - track_h2) // 2 + label_h // 2
            track_w2 = w - 2 * pad_x
            track_r = track_h2 // 2
            track_rect = QRectF(track_x, track_y, track_w2, track_h2)

            # Track
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QBrush(QColor(255, 255, 255, 25)))
            painter.drawRoundedRect(track_rect, track_r, track_r)

            # Fill (from left)
            fill_w = max(0.0, track_w2 * ratio)
            if fill_w > 1:
                fill_rect = QRectF(track_x, track_y, fill_w, track_h2)
                painter.setBrush(QBrush(self._bar_color))
                painter.drawRoundedRect(fill_rect, track_r, track_r)

            # Value
            if self._show_value:
                f_val = QFont(["Inter", "Helvetica Neue", "Arial"])
                f_val.setPointSize(9)
                f_val.setWeight(QFont.Weight.DemiBold)
                painter.setFont(f_val)
                painter.setPen(QPen(QColor(T.TEXT_PRIMARY)))
                painter.drawText(
                    track_rect.toRect(),
                    Qt.AlignmentFlag.AlignCenter,
                    self._format_value(),
                )
