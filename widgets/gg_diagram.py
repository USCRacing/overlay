import math

from PyQt6.QtCore import QPointF, QRectF, QSize, Qt
from PyQt6.QtGui import QColor, QFont, QLinearGradient, QPainter, QPen
from PyQt6.QtWidgets import QWidget

import utils.theme as T


_C_PANEL_TOP = QColor(T.BG_SURFACE)
_C_PANEL_BASE = QColor(T.BG_PANEL)
_C_PANEL_BOTTOM = QColor(T.BG_APP)
_C_GRID = QColor(T.PLOT_GRID)
_C_GRID_MINOR = QColor(T.PLOT_GRID_MINOR)
_C_TEXT = QColor(T.PLOT_AXIS_TEXT)
_C_AXIS = QColor(T.TEXT_SECONDARY)
_C_POINT = QColor(T.ACCENT)
_C_POINT_GLOW = QColor(T.ACCENT_HOVER)


class GGDiagram(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self._lat_g = 0.0
        self._long_g = 0.0
        self._trail = []
        self._max_g = 2.0
        self._tail_seconds = 3.0
        self._major_tick = 1.0
        self._minor_tick = 0.5
        self._last_time = None
        self._background_color = QColor(T.BG_PANEL)
        self._background_opacity = 0.9
        self._show_axes = True
        self._x_title = "Long G"
        self._y_title = "Lat G"

        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setFixedSize(160, 160)

    def sizeHint(self):
        return QSize(160, 160)

    def minimumSizeHint(self):
        return QSize(130, 130)

    # ---------------------------------------------------------------- Public
    def set_background(self, color, opacity):
        self._background_color = QColor(color)
        self._background_opacity = max(0.0, min(1.0, float(opacity)))
        self.update()

    def set_max_g(self, value):
        self._max_g = max(0.5, float(value))
        self.update()

    def set_radial_ticks(self, major_tick, minor_tick):
        self._major_tick = self._valid_tick(major_tick, 1.0)
        self._minor_tick = self._valid_tick(minor_tick, 0.5)
        self.update()

    def set_tail_seconds(self, seconds):
        self._tail_seconds = max(0.0, float(seconds))
        if self._tail_seconds <= 0.0:
            self._trail.clear()
            self.update()
            return
        self._prune_trail(self._last_time)
        self.update()

    def set_axis_visibility(self, show_axes):
        self._show_axes = bool(show_axes)
        self.update()

    def set_axis_titles(self, x_title, y_title):
        self._x_title = x_title if x_title else "Long G"
        self._y_title = y_title if y_title else "Lat G"
        self.update()

    def set_g_values(self, lat_g, long_g, timestamp=None):
        self._lat_g = self._safe_float(lat_g)
        self._long_g = self._safe_float(long_g)

        if timestamp is None:
            timestamp = 0.0 if self._last_time is None else self._last_time + (1.0 / 30.0)
        timestamp = self._safe_float(timestamp)

        if self._last_time is not None:
            jumped_backward = timestamp < self._last_time - 0.05
            jumped_forward = timestamp > self._last_time + self._tail_seconds + 0.25
            if jumped_backward or jumped_forward:
                self._trail.clear()

        self._last_time = timestamp

        if self._tail_seconds > 0.0:
            self._trail.append((timestamp, self._lat_g, self._long_g))
            self._prune_trail(timestamp)
        else:
            self._trail.clear()

        self.update()

    def set_history_window(self, center_time, samples):
        center_time = self._safe_float(center_time)
        self._last_time = center_time
        self._trail = []

        for timestamp, lat_g, long_g in samples:
            timestamp = self._safe_float(timestamp)
            if timestamp < center_time - self._tail_seconds or timestamp > center_time:
                continue
            self._trail.append(
                (timestamp, self._safe_float(lat_g), self._safe_float(long_g))
            )

        self._trail.sort(key=lambda sample: sample[0])
        if self._trail:
            _, self._lat_g, self._long_g = self._trail[-1]
        else:
            self._lat_g = 0.0
            self._long_g = 0.0

        self.update()

    # ---------------------------------------------------------------- Paint
    def paintEvent(self, a0):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setRenderHint(QPainter.RenderHint.TextAntialiasing)

        rect = QRectF(self.rect()).adjusted(2, 2, -2, -2)
        self._draw_background(painter, rect)

        plot_rect = rect.adjusted(22, 20, -18, -24)
        self._draw_grid(painter, plot_rect)
        if self._show_axes:
            self._draw_axis_labels(painter, rect, plot_rect)
        self._draw_tail(painter, plot_rect)
        self._draw_current_point(painter, plot_rect)

    def _draw_background(self, painter, rect):
        gradient = QLinearGradient(rect.topLeft(), rect.bottomRight())
        gradient.setColorAt(0.0, _C_PANEL_TOP)
        gradient.setColorAt(0.55, _C_PANEL_BASE)
        gradient.setColorAt(1.0, _C_PANEL_BOTTOM)

        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(gradient)
        painter.drawRoundedRect(rect, T.RADIUS_LG, T.RADIUS_LG)

        if self._background_opacity > 0.01:
            overlay = QColor(self._background_color)
            overlay.setAlpha(int(255 * self._background_opacity))
            painter.setBrush(overlay)
            painter.drawRoundedRect(rect, T.RADIUS_LG, T.RADIUS_LG)

        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.setPen(QPen(QColor(255, 255, 255, 38), 1))
        painter.drawRoundedRect(rect.adjusted(0.5, 0.5, -0.5, -0.5), T.RADIUS_LG, T.RADIUS_LG)

    def _draw_grid(self, painter, plot_rect):
        center = plot_rect.center()
        radius = min(plot_rect.width(), plot_rect.height()) / 2.0

        painter.setBrush(Qt.BrushStyle.NoBrush)
        for g_value in self._tick_values(self._minor_tick, include_max=False):
            if self._is_major_tick(g_value):
                continue
            self._draw_ring(painter, center, radius, g_value, major=False)

        for g_value in self._tick_values(self._major_tick, include_max=True):
            self._draw_ring(painter, center, radius, g_value, major=True)

        self._draw_zero_axes(painter, plot_rect)

        self._draw_major_tick_labels(painter, plot_rect, radius)

    def _draw_ring(self, painter, center, radius, g_value, major):
        color = QColor(_C_GRID if major else _C_GRID_MINOR)
        color.setAlpha(96 if major else 52)
        pen = QPen(color, 1.35 if major else 0.95)
        painter.setPen(pen)
        ring_radius = radius * (g_value / self._max_g)
        painter.drawEllipse(center, ring_radius, ring_radius)

    def _draw_zero_axes(self, painter, plot_rect):
        center = plot_rect.center()
        glow = QColor(T.ACCENT)
        glow.setAlpha(34)
        glow_pen = QPen(glow, 3.0)
        glow_pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        painter.setPen(glow_pen)
        painter.drawLine(
            QPointF(plot_rect.left(), center.y()),
            QPointF(plot_rect.right(), center.y()),
        )
        painter.drawLine(
            QPointF(center.x(), plot_rect.top()),
            QPointF(center.x(), plot_rect.bottom()),
        )

        axis_color = QColor(_C_AXIS)
        axis_color.setAlpha(155)
        axis_pen = QPen(axis_color, 1.3)
        axis_pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        painter.setPen(axis_pen)
        painter.drawLine(
            QPointF(plot_rect.left(), center.y()),
            QPointF(plot_rect.right(), center.y()),
        )
        painter.drawLine(
            QPointF(center.x(), plot_rect.top()),
            QPointF(center.x(), plot_rect.bottom()),
        )

        origin = QColor(T.TEXT_PRIMARY)
        origin.setAlpha(180)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(origin)
        painter.drawEllipse(center, 2.2, 2.2)

    def _draw_major_tick_labels(self, painter, plot_rect, radius):
        painter.setFont(T.font(7, QFont.Weight.Medium))
        label_color = QColor(_C_TEXT)
        label_color.setAlpha(145)
        painter.setPen(QPen(label_color))

        center = plot_rect.center()
        for g_value in self._tick_values(self._major_tick, include_max=True):
            ring_radius = radius * (g_value / self._max_g)
            label = f"{g_value:.1f}g"
            painter.drawText(
                QRectF(center.x() + ring_radius - 34, center.y() - 12, 34, 12),
                Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter,
                label,
            )

    def _draw_axis_labels(self, painter, rect, plot_rect):
        painter.setFont(T.font(8, QFont.Weight.Medium))
        painter.setPen(QPen(_C_TEXT))
        painter.drawText(
            QRectF(plot_rect.left(), rect.bottom() - 20, plot_rect.width(), 14),
            Qt.AlignmentFlag.AlignCenter,
            self._x_title,
        )

        painter.save()
        painter.translate(rect.left() + 8, plot_rect.center().y())
        painter.rotate(-90)
        painter.drawText(
            QRectF(-plot_rect.height() / 2.0, 0, plot_rect.height(), 14),
            Qt.AlignmentFlag.AlignCenter,
            self._y_title,
        )
        painter.restore()

    def _draw_tail(self, painter, plot_rect):
        if self._tail_seconds <= 0.0 or len(self._trail) < 2:
            return

        current_time = self._last_time if self._last_time is not None else self._trail[-1][0]
        for previous, current in zip(self._trail, self._trail[1:]):
            age = max(0.0, current_time - current[0])
            fade = max(0.0, min(1.0, 1.0 - (age / self._tail_seconds)))
            if fade <= 0.0:
                continue

            start = self._point_for_values(previous[1], previous[2], plot_rect)
            end = self._point_for_values(current[1], current[2], plot_rect)
            color = QColor(T.ACCENT)
            color.setAlpha(max(38, int(220 * fade)))
            pen = QPen(color, 1.6 + 1.8 * fade)
            pen.setCapStyle(Qt.PenCapStyle.RoundCap)
            painter.setPen(pen)
            painter.drawLine(start, end)

    def _draw_current_point(self, painter, plot_rect):
        point = self._point_for_values(self._lat_g, self._long_g, plot_rect)

        glow = QColor(_C_POINT_GLOW)
        glow.setAlpha(52)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(glow)
        painter.drawEllipse(point, 9.0, 9.0)

        painter.setBrush(_C_POINT)
        painter.setPen(QPen(QColor(255, 255, 255, 185), 1))
        painter.drawEllipse(point, 4.8, 4.8)

    # ---------------------------------------------------------------- Helpers
    def _point_for_values(self, lat_g, long_g, plot_rect):
        radius = min(plot_rect.width(), plot_rect.height()) / 2.0
        center = plot_rect.center()
        long_g = max(-self._max_g, min(self._max_g, float(long_g)))
        lat_g = max(-self._max_g, min(self._max_g, float(lat_g)))
        return QPointF(
            center.x() + (long_g / self._max_g) * radius,
            center.y() - (lat_g / self._max_g) * radius,
        )

    def _prune_trail(self, current_time):
        if current_time is None or self._tail_seconds <= 0.0:
            return
        cutoff = current_time - self._tail_seconds
        self._trail = [sample for sample in self._trail if sample[0] >= cutoff]

    def _tick_values(self, interval, include_max):
        interval = self._valid_tick(interval, self._max_g)
        values = []
        value = interval
        while value < self._max_g - 0.001:
            values.append(round(value, 3))
            value += interval

        if include_max and not any(abs(value - self._max_g) < 0.001 for value in values):
            values.append(self._max_g)
        return values

    def _is_major_tick(self, g_value):
        if abs(g_value - self._max_g) < 0.001:
            return True
        ratio = g_value / self._valid_tick(self._major_tick, self._max_g)
        return abs(ratio - round(ratio)) < 0.001

    @staticmethod
    def _safe_float(value):
        try:
            value = float(value)
        except (TypeError, ValueError):
            return 0.0
        if not math.isfinite(value):
            return 0.0
        return value

    @staticmethod
    def _valid_tick(value, fallback):
        try:
            value = float(value)
        except (TypeError, ValueError):
            value = fallback
        if not math.isfinite(value) or value <= 0.0:
            return fallback
        return value
