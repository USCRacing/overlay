import math

from PyQt6.QtCore import QPointF, QRectF, QSize, Qt
from PyQt6.QtGui import QColor, QFont, QLinearGradient, QPainter, QPainterPath, QPen
from PyQt6.QtWidgets import QWidget

import utils.theme as T


class InputHud(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self._throttle = 0.0
        self._brake = 0.0
        self._steering = 0.0
        self._smoothed_steering = 0.0
        self._history = []
        self._history_seconds = 4.0
        self._steering_degrees_range = 450.0
        self._last_time = None
        self._background_color = QColor(T.INSTRUMENT_INPUT_BG)
        self._background_opacity = 0.78

        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setFixedSize(360, 110)

    def sizeHint(self):
        return QSize(360, 110)

    def minimumSizeHint(self):
        return QSize(300, 92)

    def set_background(self, color, opacity):
        self._background_color = QColor(color)
        self._background_opacity = max(0.0, min(1.0, float(opacity)))
        self.update()

    def set_history_seconds(self, seconds):
        self._history_seconds = max(1.0, min(8.0, float(seconds)))
        self._prune_history(self._last_time)
        self.update()

    def set_steering_degrees_range(self, degrees):
        self._steering_degrees_range = max(1.0, float(degrees))
        self.update()

    def set_inputs(self, throttle, brake, steering_angle, timestamp=None):
        if timestamp is None:
            timestamp = 0.0 if self._last_time is None else self._last_time + 1.0 / 30.0
        timestamp = self._safe_float(timestamp)

        throttle_norm = self._normalize_pedal(throttle)
        brake_norm = self._normalize_pedal(brake)
        steering_norm = self._normalize_steering(steering_angle)

        if self._last_time is not None:
            jumped_backward = timestamp < self._last_time - 0.05
            jumped_forward = timestamp > self._last_time + self._history_seconds + 0.25
            if jumped_backward or jumped_forward:
                self._history.clear()
                self._smoothed_steering = steering_norm

        smoothing = 0.32
        self._smoothed_steering += (steering_norm - self._smoothed_steering) * smoothing
        self._last_time = timestamp
        self._throttle = throttle_norm
        self._brake = brake_norm
        self._steering = self._smoothed_steering

        self._history.append((timestamp, throttle_norm, brake_norm, self._steering))
        self._prune_history(timestamp)
        self.update()

    def set_history_window(self, center_time, samples):
        center_time = self._safe_float(center_time)
        self._last_time = center_time
        self._history = []

        for timestamp, throttle, brake, steering_angle in samples:
            timestamp = self._safe_float(timestamp)
            if (
                timestamp < center_time - self._history_seconds
                or timestamp > center_time
            ):
                continue
            self._history.append(
                (
                    timestamp,
                    self._normalize_pedal(throttle),
                    self._normalize_pedal(brake),
                    self._normalize_steering(steering_angle),
                )
            )

        self._history.sort(key=lambda sample: sample[0])
        if self._history:
            _, self._throttle, self._brake, self._steering = self._history[-1]
            self._smoothed_steering = self._steering
        else:
            self._throttle = 0.0
            self._brake = 0.0
            self._steering = 0.0
            self._smoothed_steering = 0.0

        self.update()

    def paintEvent(self, a0):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setRenderHint(QPainter.RenderHint.TextAntialiasing)

        rect = QRectF(self.rect()).adjusted(3, 3, -3, -3)
        self._draw_background(painter, rect)

        content = rect.adjusted(14, 12, -12, -12)
        summary_w = 74
        gap = 12
        graph_rect = QRectF(
            content.left(),
            content.top() + 2,
            content.width() - summary_w - gap,
            content.height() - 4,
        )
        summary_rect = QRectF(
            graph_rect.right() + gap,
            content.top(),
            summary_w,
            content.height(),
        )

        self._draw_graph(painter, graph_rect)
        self._draw_summary(painter, summary_rect)

    def _draw_background(self, painter, rect):
        radius = T.RADIUS_LG
        shadow = QColor(0, 0, 0, 80)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(shadow)
        painter.drawRoundedRect(rect.adjusted(0, 3, 0, 3), radius, radius)

        base = QColor(self._background_color)
        base.setAlpha(int(255 * self._background_opacity))
        gradient = QLinearGradient(rect.topLeft(), rect.bottomLeft())
        top = QColor(42, 45, 50, base.alpha())
        bottom = QColor(base)
        gradient.setColorAt(0.0, top)
        gradient.setColorAt(0.45, base)
        gradient.setColorAt(1.0, bottom.darker(135))

        painter.setBrush(gradient)
        painter.drawRoundedRect(rect, radius, radius)

        highlight = QColor(255, 255, 255, 34)
        painter.setPen(QPen(highlight, 1.0))
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawRoundedRect(rect.adjusted(0.5, 0.5, -0.5, -0.5), radius, radius)

    def _draw_graph(self, painter, rect):
        painter.save()
        painter.setClipRect(rect)

        grid = QColor(255, 255, 255, 22)
        axis = QColor(255, 255, 255, 42)
        painter.setPen(QPen(grid, 1))
        for i in range(1, 4):
            y = rect.top() + rect.height() * i / 4.0
            painter.drawLine(QPointF(rect.left(), y), QPointF(rect.right(), y))

        center_y = rect.center().y()
        painter.setPen(QPen(axis, 1.2))
        painter.drawLine(QPointF(rect.left(), center_y), QPointF(rect.right(), center_y))

        if len(self._history) >= 2:
            now = self._history[-1][0]
            self._draw_trace(painter, rect, now, 1, QColor(T.SUCCESS))
            self._draw_trace(painter, rect, now, 2, QColor(T.ERROR))
            self._draw_trace(painter, rect, now, 3, QColor(T.INSTRUMENT_BRIGHT_VALUE), center=True)

        painter.restore()

        label_color = QColor(T.TEXT_SECONDARY)
        label_color.setAlpha(150)
        painter.setFont(T.font(7, QFont.Weight.DemiBold))
        painter.setPen(QPen(label_color))
        painter.drawText(
            rect.adjusted(2, -1, -2, -2),
            Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignTop,
            "INPUT",
        )

    def _draw_trace(self, painter, rect, now, value_index, color, center=False):
        path = QPainterPath()
        started = False
        start_time = now - self._history_seconds

        for sample in self._history:
            timestamp = sample[0]
            if timestamp < start_time:
                continue
            x = rect.left() + ((timestamp - start_time) / self._history_seconds) * rect.width()
            value = sample[value_index]
            if center:
                y = rect.center().y() - value * (rect.height() * 0.42)
            else:
                y = rect.bottom() - value * rect.height()
            point = QPointF(x, y)
            if not started:
                path.moveTo(point)
                started = True
            else:
                path.lineTo(point)

        if not started:
            return

        glow = QColor(color)
        glow.setAlpha(58)
        glow_pen = QPen(glow, 4.2)
        glow_pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        glow_pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
        painter.setPen(glow_pen)
        painter.drawPath(path)

        line = QColor(color)
        line.setAlpha(232)
        pen = QPen(line, 1.9 if center else 2.2)
        pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
        painter.setPen(pen)
        painter.drawPath(path)

    def _draw_summary(self, painter, rect):
        divider = QColor(255, 255, 255, 32)
        painter.setPen(QPen(divider, 1))
        painter.drawLine(
            QPointF(rect.left() - 6, rect.top() + 4),
            QPointF(rect.left() - 6, rect.bottom() - 4),
        )

        bar_w = 15
        bar_h = rect.height() - 30
        bar_y = rect.top() + 10
        throttle_x = rect.left() + 8
        brake_x = throttle_x + bar_w + 8

        self._draw_vertical_bar(
            painter,
            QRectF(throttle_x, bar_y, bar_w, bar_h),
            self._throttle,
            QColor(T.SUCCESS),
            "T",
        )
        self._draw_vertical_bar(
            painter,
            QRectF(brake_x, bar_y, bar_w, bar_h),
            self._brake,
            QColor(T.ERROR),
            "B",
        )
        self._draw_steering_indicator(
            painter, QRectF(rect.left() + 2, rect.bottom() - 18, rect.width() - 4, 14)
        )
        self._draw_wheel_anchor(painter, QRectF(rect.right() - 22, rect.top() + 12, 16, 16))

    def _draw_vertical_bar(self, painter, rect, value, color, label):
        track = QColor(255, 255, 255, 28)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(track)
        painter.drawRoundedRect(rect, 4, 4)

        fill_h = rect.height() * value
        if fill_h > 0.5:
            fill_rect = QRectF(rect.left(), rect.bottom() - fill_h, rect.width(), fill_h)
            painter.setBrush(color)
            painter.drawRoundedRect(fill_rect, 4, 4)

        painter.setFont(T.font(7, QFont.Weight.Bold))
        painter.setPen(QPen(QColor(T.TEXT_PRIMARY)))
        painter.drawText(
            rect.adjusted(-4, -11, 4, 0),
            Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignTop,
            label,
        )

    def _draw_steering_indicator(self, painter, rect):
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(255, 255, 255, 28))
        painter.drawRoundedRect(rect, rect.height() / 2, rect.height() / 2)

        center = rect.center().x()
        painter.setPen(QPen(QColor(255, 255, 255, 82), 1))
        painter.drawLine(QPointF(center, rect.top() + 2), QPointF(center, rect.bottom() - 2))

        knob_x = center - self._steering * (rect.width() * 0.44)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(T.INSTRUMENT_BRIGHT_VALUE))
        painter.drawEllipse(QPointF(knob_x, rect.center().y()), 4.2, 4.2)

    def _draw_wheel_anchor(self, painter, rect):
        color = QColor(255, 255, 255, 150)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.setPen(QPen(color, 1.4))
        painter.drawEllipse(rect)
        center = rect.center()
        painter.drawLine(center, QPointF(center.x(), rect.top() + 3))
        painter.drawLine(center, QPointF(rect.left() + 3, rect.bottom() - 4))
        painter.drawLine(center, QPointF(rect.right() - 3, rect.bottom() - 4))

    def _prune_history(self, now):
        if now is None:
            return
        cutoff = now - self._history_seconds
        self._history = [sample for sample in self._history if sample[0] >= cutoff]

    def _normalize_pedal(self, value):
        value = self._safe_float(value)
        if value <= 1.5:
            return max(0.0, min(1.0, value))
        return max(0.0, min(1.0, value / 100.0))

    def _normalize_steering(self, value):
        value = self._safe_float(value)
        if -1.0 <= value <= 1.0:
            return max(-1.0, min(1.0, value))
        return max(-1.0, min(1.0, value / self._steering_degrees_range))

    def _safe_float(self, value):
        try:
            value = float(value)
        except (TypeError, ValueError):
            return 0.0
        if not math.isfinite(value):
            return 0.0
        return value
