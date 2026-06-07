import math

from PyQt6.QtWidgets import QWidget
from PyQt6.QtGui import QPainter, QColor, QPen, QBrush, QFont, QFontMetrics, QPainterPath
from PyQt6.QtCore import Qt, QPointF, QRectF, QSize

import utils.theme as T


class TextOverlay(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self._value = None
        self._format = "{value}"
        self._title = ""
        self._channel_name = ""
        self._text_color = QColor(T.TEXT_PRIMARY)
        self._font_size = 16
        self._title_font_size = 16
        self._show_graph = True
        self._graph_min = 0.0
        self._graph_max = 100.0
        self._graph_line_color = QColor(T.ACCENT)
        self._show_minor_lines = False
        self._minor_interval = 10.0
        self._history_seconds = 4.0
        self._history = []
        self._last_time = None
        self._background_color = QColor("#000000")
        self._background_opacity = 1.0
        self._graph_size = (300, 100)
        self._compact_size = (220, 52)
        self._font_cache = {}
        self.setFixedSize(300, 100)

    def sizeHint(self):
        return QSize(300, 100)

    def minimumSizeHint(self):
        return QSize(220, 64)

    def set_value(self, value, timestamp=None):
        if timestamp is None:
            timestamp = 0.0 if self._last_time is None else self._last_time + 1.0 / 30.0
        timestamp = self._safe_float(timestamp)

        if self._last_time is not None:
            jumped_backward = timestamp < self._last_time - 0.05
            jumped_forward = timestamp > self._last_time + self._history_seconds + 0.25
            if jumped_backward or jumped_forward:
                self._history.clear()

        self._last_time = timestamp
        self._value = value
        numeric_value = self._safe_float(value)
        if math.isfinite(numeric_value):
            self._history.append((timestamp, numeric_value))
            self._prune_history(timestamp)
        self._fit_compact_width_to_text()
        self.update()

    def set_history_window(self, center_time, value, samples, resize=True):
        center_time = self._safe_float(center_time)
        if not math.isfinite(center_time):
            center_time = 0.0

        self._last_time = center_time
        self._value = value
        self._history = []

        for timestamp, sample_value in samples:
            timestamp = self._safe_float(timestamp)
            numeric_value = self._safe_float(sample_value)
            if (
                not math.isfinite(timestamp)
                or not math.isfinite(numeric_value)
                or timestamp < center_time - self._history_seconds
                or timestamp > center_time
            ):
                continue
            self._history.append((timestamp, numeric_value))

        self._history.sort(key=lambda sample: sample[0])
        if resize:
            self._fit_compact_width_to_text()
        self.update()

    def set_format(self, fmt):
        self._format = fmt if fmt else "{value}"
        self.update()

    def set_title(self, title):
        self._title = title or ""
        self._fit_compact_width_to_text()
        self.update()

    def set_channel_name(self, name):
        self._channel_name = name or ""
        self._fit_compact_width_to_text()
        self.update()

    def set_text_color(self, color):
        self._text_color = color
        self.update()

    def set_font_size(self, size):
        self._font_size = max(8, int(size))
        self._fit_compact_width_to_text()
        self.update()

    def set_title_font_size(self, size):
        self._title_font_size = max(8, int(size))
        self._fit_compact_width_to_text()
        self.update()

    def set_show_graph(self, show):
        self._show_graph = bool(show)
        self.setFixedSize(*(self._graph_size if self._show_graph else self._compact_size))
        self._fit_compact_width_to_text()
        self.updateGeometry()
        self.update()

    def set_graph_range(self, min_value, max_value):
        min_value = self._safe_float(min_value)
        max_value = self._safe_float(max_value)
        if not math.isfinite(min_value):
            min_value = 0.0
        if not math.isfinite(max_value):
            max_value = min_value + 1.0
        if max_value <= min_value:
            max_value = min_value + 1.0
        self._graph_min = min_value
        self._graph_max = max_value
        self.update()

    def set_graph_line_color(self, color):
        self._graph_line_color = QColor(color)
        self.update()

    def set_minor_lines(self, show, interval):
        self._show_minor_lines = bool(show)
        interval = self._safe_float(interval)
        if not math.isfinite(interval) or interval <= 0:
            interval = 1.0
        self._minor_interval = interval
        self.update()

    def set_history_seconds(self, seconds):
        self._history_seconds = max(1.0, min(30.0, self._safe_float(seconds)))
        self._prune_history(self._last_time)
        self.update()

    def set_background(self, color, opacity):
        self._background_color = color
        self._background_opacity = max(0.0, min(1.0, opacity))
        self.update()

    def _formatted_text(self) -> str:
        if self._value is None:
            return "--"
        numeric_value = self._safe_float(self._value)
        if not math.isfinite(numeric_value):
            return "--"
        try:
            return self._format.format(value=self._value)
        except (AttributeError, IndexError, KeyError, TypeError, ValueError):
            return str(self._value)

    def _display_title(self):
        return self._title.strip() or self._channel_name or "Channel"

    def _font(self, size, weight=QFont.Weight.Normal):
        key = (int(size), weight)
        if key not in self._font_cache:
            self._font_cache[key] = T.font(*key)
        return self._font_cache[key]

    def paintEvent(self, a0):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setRenderHint(QPainter.RenderHint.TextAntialiasing)

        rect = QRectF(self.rect()).adjusted(1, 1, -1, -1)
        self._draw_background(painter, rect)

        if self._show_graph:
            self._draw_graph_layout(painter, rect.adjusted(12, 10, -12, -10))
        else:
            self._draw_compact_layout(painter, rect.adjusted(10, 6, -10, -6))

    def _draw_background(self, painter, rect):
        bg = QColor(self._background_color)
        bg.setAlpha(int(255 * self._background_opacity))
        border_alpha = max(0, int(50 * self._background_opacity))
        painter.setBrush(QBrush(bg))
        painter.setPen(QPen(QColor(255, 255, 255, border_alpha), 1))
        painter.drawRoundedRect(rect, T.RADIUS_MD, T.RADIUS_MD)

    def _draw_compact_layout(self, painter, rect):
        gap = 10
        value_font = self._font(self._font_size, QFont.Weight.DemiBold)
        value_width = QFontMetrics(value_font).horizontalAdvance(self._formatted_text()) + 8
        value_width = min(max(34, value_width), max(34, rect.width() * 0.48))
        title_w = max(20, rect.width() - value_width - gap)
        title_rect = QRectF(rect.left(), rect.top(), title_w, rect.height())
        value_rect = QRectF(
            title_rect.right() + gap,
            rect.top(),
            max(20, rect.width() - title_w - gap),
            rect.height(),
        )

        painter.setFont(self._font(self._title_font_size, QFont.Weight.DemiBold))
        painter.setPen(QPen(self._text_color))
        painter.drawText(
            title_rect,
            Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
            self._display_title(),
        )

        painter.setFont(value_font)
        painter.setPen(QPen(self._text_color))
        painter.drawText(
            value_rect,
            Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter,
            self._formatted_text(),
        )

    def _draw_graph_layout(self, painter, rect):
        value_w = max(72, min(112, rect.width() * 0.35))
        gap = 12
        graph_rect = QRectF(
            rect.left(),
            rect.top(),
            rect.width() - value_w - gap,
            rect.height(),
        )
        value_rect = QRectF(
            graph_rect.right() + gap,
            graph_rect.top(),
            value_w,
            graph_rect.height(),
        )

        self._draw_graph(painter, graph_rect)
        self._draw_value_summary(painter, value_rect)

    def _draw_graph(self, painter, rect):
        painter.save()
        painter.setClipRect(rect)

        grid = QColor(255, 255, 255, 24)
        painter.setPen(QPen(grid, 1))
        for i in range(1, 4):
            y = rect.top() + rect.height() * i / 4.0
            painter.drawLine(QPointF(rect.left(), y), QPointF(rect.right(), y))

        if self._show_minor_lines:
            self._draw_minor_lines(painter, rect)

        boundary = QColor(255, 255, 255, 42)
        painter.setPen(QPen(boundary, 1.1))
        painter.drawLine(
            QPointF(rect.left(), rect.top() + 0.5),
            QPointF(rect.right(), rect.top() + 0.5),
        )
        painter.drawLine(
            QPointF(rect.left(), rect.bottom() - 0.5),
            QPointF(rect.right(), rect.bottom() - 0.5),
        )

        zero_y = self._y_for_value(rect, 0.0)
        if rect.top() <= zero_y <= rect.bottom():
            axis = QColor(255, 255, 255, 42)
            painter.setPen(QPen(axis, 1.1))
            painter.drawLine(QPointF(rect.left(), zero_y), QPointF(rect.right(), zero_y))

        if len(self._history) >= 2:
            self._draw_trace(painter, rect)

        painter.restore()
        self._draw_range_labels(painter, rect)

    def _draw_minor_lines(self, painter, rect):
        if self._minor_interval <= 0:
            return

        first_value = math.ceil(self._graph_min / self._minor_interval) * self._minor_interval
        minor_color = QColor(255, 255, 255, 32)
        label_color = QColor(T.TEXT_SECONDARY)
        label_color.setAlpha(150)
        painter.setFont(self._font(7, QFont.Weight.DemiBold))

        value = first_value
        max_steps = 500
        steps = 0
        while value < self._graph_max and steps < max_steps:
            if value > self._graph_min:
                y = self._y_for_value(rect, value)
                painter.setPen(QPen(minor_color, 1))
                painter.drawLine(QPointF(rect.left(), y), QPointF(rect.right(), y))
                painter.setPen(QPen(label_color))
                painter.drawText(
                    QRectF(rect.left() + 3, y - 8, 43, 16),
                    Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
                    self._format_axis_value(value),
                )
            value += self._minor_interval
            steps += 1

    def _draw_trace(self, painter, rect):
        now = self._history[-1][0]
        start_time = now - self._history_seconds
        path = QPainterPath()
        started = False

        for timestamp, value in self._history:
            if timestamp < start_time:
                continue
            x = rect.left() + ((timestamp - start_time) / self._history_seconds) * rect.width()
            y = self._y_for_value(rect, value)
            point = QPointF(x, y)
            if not started:
                path.moveTo(point)
                started = True
            else:
                path.lineTo(point)

        if not started:
            return

        line = QColor(self._graph_line_color)
        line.setAlpha(232)
        pen = QPen(line, 2.1)
        pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
        painter.setPen(pen)
        painter.drawPath(path)

    def _draw_range_labels(self, painter, rect):
        label_color = QColor(T.TEXT_SECONDARY)
        label_color.setAlpha(165)
        painter.setFont(self._font(7, QFont.Weight.DemiBold))
        painter.setPen(QPen(label_color))
        painter.drawText(
            rect.adjusted(3, 0, -3, 0),
            Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignTop,
            self._format_axis_value(self._graph_max),
        )
        painter.drawText(
            rect.adjusted(3, 0, -3, -1),
            Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignBottom,
            self._format_axis_value(self._graph_min),
        )

    def _draw_value_summary(self, painter, rect):
        divider = QColor(255, 255, 255, 32)
        painter.setPen(QPen(divider, 1))
        painter.drawLine(
            QPointF(rect.left() - 6, rect.top() + 2),
            QPointF(rect.left() - 6, rect.bottom() - 2),
        )

        title_h = min(rect.height() * 0.45, max(16, self._title_font_size + 6))
        title_rect = QRectF(rect.left(), rect.top(), rect.width(), title_h)
        value_rect = QRectF(
            rect.left(),
            title_rect.bottom(),
            rect.width(),
            max(12, rect.height() - title_h),
        )

        painter.setFont(self._font(self._title_font_size, QFont.Weight.DemiBold))
        painter.setPen(QPen(self._text_color))
        painter.drawText(
            title_rect,
            Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignVCenter,
            self._display_title(),
        )

        painter.setFont(self._font(max(8, self._font_size), QFont.Weight.DemiBold))
        painter.setPen(QPen(self._text_color))
        painter.drawText(
            value_rect,
            Qt.AlignmentFlag.AlignCenter,
            self._formatted_text(),
        )

    def _y_for_value(self, rect, value):
        span = max(0.000001, self._graph_max - self._graph_min)
        ratio = (self._safe_float(value) - self._graph_min) / span
        ratio = max(0.0, min(1.0, ratio))
        return rect.bottom() - ratio * rect.height()

    @staticmethod
    def _format_axis_value(value):
        if not math.isfinite(value):
            return "--"
        abs_value = abs(value)
        if abs_value >= 1000:
            return f"{value:.0f}"
        if abs_value >= 100:
            return f"{value:.1f}"
        return f"{value:.2f}".rstrip("0").rstrip(".")

    def _fit_compact_width_to_text(self):
        if self._show_graph:
            return
        title_font = self._font(self._title_font_size, QFont.Weight.DemiBold)
        value_font = self._font(self._font_size, QFont.Weight.DemiBold)
        title_width = QFontMetrics(title_font).horizontalAdvance(self._display_title())
        value_width = QFontMetrics(value_font).horizontalAdvance(self._formatted_text())
        required_width = max(self._compact_size[0], title_width + value_width + 44)
        required_height = max(
            self._compact_size[1],
            QFontMetrics(title_font).height() + 16,
            QFontMetrics(value_font).height() + 16,
        )
        if self.width() != required_width or self.height() != required_height:
            self.setFixedSize(required_width, required_height)
            self.updateGeometry()

    def _prune_history(self, now):
        if now is None:
            return
        cutoff = now - self._history_seconds
        self._history = [sample for sample in self._history if sample[0] >= cutoff]

    @staticmethod
    def _safe_float(value):
        try:
            return float(value)
        except (TypeError, ValueError):
            return math.nan
