import math

import numpy as np
from PyQt6.QtCore import QPointF, QRectF, QSize, Qt
from PyQt6.QtGui import (
    QColor,
    QFont,
    QLinearGradient,
    QPainter,
    QPainterPath,
    QPen,
    QRadialGradient,
)
from PyQt6.QtWidgets import QWidget

import utils.theme as T
from parsers.gps_parser import gps_to_xy


_C_TRACK_MUTED = QColor(255, 255, 255, 72)
_C_TRACK_GLOW = QColor("#F2D86B")
_C_TRACK_HOT = QColor("#FF9A3C")
_C_CAR = QColor("#E83030")
_C_LABEL = QColor("#BFBFBF")
_C_DIAL_EDGE = QColor("#080808")
_C_DIAL_BASE = QColor("#141414")
_C_DIAL_TOP = QColor("#242424")
_FONT_FAMILIES = ["Inter", "Helvetica Neue", "Arial"]


class GPSTrack(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self._lat_data = None
        self._lon_data = None
        self._time_data = None
        self._x_data = None
        self._y_data = None
        self._current_time = 0.0
        self._time_window = 10.0
        self._window_before = 10.0
        self._window_after = 10.0
        self._arrow_scale = 0.7
        self._speedometer_scale = 1.0
        self._speed = None
        self._speed_label = "km/h"
        self._ref_lat = None
        self._ref_lon = None
        self._current_index = None
        self._visible_indices = np.array([], dtype=int)
        self._map_bounds = None
        self._background_color = QColor(_C_DIAL_BASE)
        self._background_opacity = 0.9

        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setFixedSize(150, 150)

    def sizeHint(self):
        return QSize(150, 150)

    def minimumSizeHint(self):
        return QSize(120, 120)

    def set_track_data(self, lat_array, lon_array, time_array=None):
        self._lat_data = np.asarray(lat_array, dtype=np.float64)
        self._lon_data = np.asarray(lon_array, dtype=np.float64)

        if time_array is not None:
            self._time_data = np.asarray(time_array, dtype=np.float64)
        else:
            self._time_data = np.arange(len(self._lat_data), dtype=np.float64)

        self._x_data = None
        self._y_data = None
        self._current_index = None
        self._visible_indices = np.array([], dtype=int)
        self._map_bounds = None

        usable_len = min(len(self._lat_data), len(self._lon_data), len(self._time_data))
        if usable_len <= 0:
            self.update()
            return

        self._lat_data = self._lat_data[:usable_len]
        self._lon_data = self._lon_data[:usable_len]
        self._time_data = self._time_data[:usable_len]

        valid = np.isfinite(self._lat_data) & np.isfinite(self._lon_data)
        if not np.any(valid):
            self.update()
            return

        first_idx = int(np.flatnonzero(valid)[0])
        self._ref_lat = float(self._lat_data[first_idx])
        self._ref_lon = float(self._lon_data[first_idx])
        self._x_data, self._y_data = gps_to_xy(
            self._lat_data, self._lon_data, self._ref_lat, self._ref_lon
        )
        self._x_data = np.asarray(self._x_data, dtype=np.float64)
        self._y_data = np.asarray(self._y_data, dtype=np.float64)

        self._update_display()

    def set_background(self, color, opacity):
        self._background_color = QColor(color)
        self._background_opacity = max(0.0, min(1.0, opacity))
        self.update()

    def set_current_time(self, time):
        self._current_time = float(time)
        self._update_display()

    def set_time_window(self, seconds):
        self._time_window = max(0.1, float(seconds))
        self._window_before = self._time_window
        self._window_after = self._time_window
        self._update_display()

    def set_time_window_bounds(self, before_seconds, after_seconds):
        self._window_before = max(0.0, float(before_seconds))
        self._window_after = max(0.0, float(after_seconds))
        self._time_window = max(self._window_before, self._window_after, 0.1)
        self._update_display()

    def set_arrow_size(self, scale_percent):
        self._arrow_scale = max(0.35, min(1.4, float(scale_percent) / 100.0))
        self.update()

    def set_arrow_scale(self, scale):
        self._arrow_scale = max(0.35, min(1.4, float(scale)))
        self._update_display()

    def set_speed(self, value):
        try:
            self._speed = float(value) if value is not None else None
        except (TypeError, ValueError):
            self._speed = None
        self.update()

    def set_speed_label(self, text):
        self._speed_label = text if text else "km/h"
        self.update()

    def set_speedometer_size(self, scale_percent):
        self._speedometer_scale = max(0.6, min(1.6, float(scale_percent) / 100.0))
        self.update()

    def _update_display(self):
        if self._time_data is None or self._x_data is None or len(self._time_data) == 0:
            self._visible_indices = np.array([], dtype=int)
            self._current_index = None
            self._map_bounds = None
            self.update()
            return

        window_start = self._current_time - self._window_before
        window_end = self._current_time + self._window_after
        finite = np.isfinite(self._x_data) & np.isfinite(self._y_data)
        mask = (self._time_data >= window_start) & (self._time_data <= window_end) & finite
        self._visible_indices = np.flatnonzero(mask)

        if len(self._visible_indices) == 0:
            self._current_index = None
            self._map_bounds = None
        else:
            x_values = self._x_data[self._visible_indices]
            y_values = self._y_data[self._visible_indices]
            x_min, x_max = float(np.min(x_values)), float(np.max(x_values))
            y_min, y_max = float(np.min(y_values)), float(np.max(y_values))
            x_range = x_max - x_min
            y_range = y_max - y_min
            max_range = max(x_range, y_range, 20.0)
            x_center = (x_min + x_max) / 2.0
            y_center = (y_min + y_max) / 2.0
            self._map_bounds = (
                x_center - max_range / 2.0,
                y_center - max_range / 2.0,
                max_range,
            )
            visible_time = self._time_data[self._visible_indices]
            self._current_index = int(
                self._visible_indices[np.argmin(np.abs(visible_time - self._current_time))]
            )

        self.update()

    def paintEvent(self, a0):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setRenderHint(QPainter.RenderHint.TextAntialiasing)

        draw_rect = self.rect().adjusted(2, 2, -2, -2)
        self._draw_background(painter, QRectF(draw_rect))

        plot_rect = QRectF(draw_rect).adjusted(15, 18, -15, -19)
        if self._x_data is None or len(self._visible_indices) == 0:
            self._draw_empty_state(painter, plot_rect)
            self._draw_speedometer(painter, QRectF(draw_rect))
            self._draw_label(painter, QRectF(draw_rect))
            return

        points = self._mapped_visible_points(plot_rect)
        if len(points) >= 2:
            self._draw_track(painter, points)
            self._draw_active_trace(painter, points)

        car_point = self._mapped_point(self._current_index, plot_rect)
        if car_point is not None:
            heading = self._heading_angle(plot_rect)
            side = min(plot_rect.width(), plot_rect.height())
            self._draw_car_marker(painter, car_point, heading, side)

        self._draw_speedometer(painter, QRectF(draw_rect))
        self._draw_label(painter, QRectF(draw_rect))

    def _draw_background(self, painter, rect):
        bg = QColor(self._background_color)
        bg.setAlpha(int(255 * self._background_opacity))

        outer_grad = QLinearGradient(rect.topLeft(), rect.bottomRight())
        outer_grad.setColorAt(0.00, _C_DIAL_TOP)
        outer_grad.setColorAt(0.48, _C_DIAL_BASE)
        outer_grad.setColorAt(1.00, _C_DIAL_EDGE)

        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(outer_grad)
        painter.drawRoundedRect(rect, T.RADIUS_LG, T.RADIUS_LG)

        if self._background_opacity > 0.01:
            painter.setBrush(bg)
            painter.drawRoundedRect(rect, T.RADIUS_LG, T.RADIUS_LG)

        border_alpha = max(18, int(52 * max(self._background_opacity, 0.35)))
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.setPen(QPen(QColor(255, 255, 255, border_alpha), 1))
        painter.drawRoundedRect(rect.adjusted(0.5, 0.5, -0.5, -0.5), T.RADIUS_LG, T.RADIUS_LG)

        inner = rect.adjusted(8, 8, -8, -8)
        vignette = QRadialGradient(inner.center(), inner.width() * 0.9)
        vignette.setColorAt(0.00, QColor(255, 255, 255, 5))
        vignette.setColorAt(0.76, QColor(255, 255, 255, 0))
        vignette.setColorAt(1.00, QColor(0, 0, 0, 42))
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(vignette)
        painter.drawRoundedRect(inner, T.RADIUS_MD, T.RADIUS_MD)

        orange_glow = QRadialGradient(QPointF(inner.right(), inner.bottom()), inner.width() * 0.72)
        orange_glow.setColorAt(
            0.00, QColor(_C_TRACK_HOT.red(), _C_TRACK_HOT.green(), _C_TRACK_HOT.blue(), 34)
        )
        orange_glow.setColorAt(
            0.42, QColor(_C_TRACK_HOT.red(), _C_TRACK_HOT.green(), _C_TRACK_HOT.blue(), 14)
        )
        orange_glow.setColorAt(1.00, QColor(0, 0, 0, 0))
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(orange_glow)
        painter.drawRoundedRect(inner, T.RADIUS_MD, T.RADIUS_MD)

        painter.setBrush(Qt.BrushStyle.NoBrush)

    def _draw_empty_state(self, painter, plot_rect):
        painter.setPen(QPen(QColor(255, 255, 255, 32), 1))
        painter.drawLine(
            QPointF(plot_rect.left(), plot_rect.center().y()),
            QPointF(plot_rect.right(), plot_rect.center().y()),
        )
        painter.drawLine(
            QPointF(plot_rect.center().x(), plot_rect.top()),
            QPointF(plot_rect.center().x(), plot_rect.bottom()),
        )

    def _draw_track(self, painter, points):
        glow_color = QColor(_C_TRACK_GLOW.red(), _C_TRACK_GLOW.green(), _C_TRACK_GLOW.blue(), 38)
        glow_pen = QPen(glow_color, 7)
        glow_pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        glow_pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
        shadow_pen = QPen(QColor(0, 0, 0, 120), 4)
        shadow_pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        shadow_pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
        base_pen = QPen(_C_TRACK_MUTED, 2)
        base_pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        base_pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)

        for segment in self._split_point_segments(points):
            if len(segment) < 2:
                continue
            path = self._path_from_points(segment)

            painter.setPen(glow_pen)
            painter.drawPath(path)
            painter.setPen(shadow_pen)
            painter.drawPath(path)
            painter.setPen(base_pen)
            painter.drawPath(path)

    def _draw_active_trace(self, painter, points):
        if self._current_index is None:
            return

        try:
            current_pos = int(np.where(self._visible_indices == self._current_index)[0][0])
        except IndexError:
            return

        start = max(0, current_pos - max(2, len(points) // 5))
        active_points = points[start : current_pos + 1]
        if len(active_points) < 2:
            return

        grad = QLinearGradient(active_points[0], active_points[-1])
        grad.setColorAt(
            0.00,
            QColor(_C_TRACK_GLOW.red(), _C_TRACK_GLOW.green(), _C_TRACK_GLOW.blue(), 70),
        )
        grad.setColorAt(1.00, _C_TRACK_HOT)

        pen = QPen(grad, 3)
        pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
        painter.setPen(pen)
        for segment in self._split_point_segments(active_points):
            if len(segment) >= 2:
                painter.drawPath(self._path_from_points(segment))

    def _draw_car_marker(self, painter, point, heading, side):
        radius = max(3.5, side * 0.04 * self._arrow_scale)

        if heading is not None:
            tip_len = radius * 2.0
            wing = radius * 0.78
            painter.save()
            painter.translate(point)
            painter.rotate(heading)
            marker = QPainterPath()
            marker.moveTo(tip_len, 0)
            marker.lineTo(-radius * 0.65, -wing)
            marker.lineTo(-radius * 0.25, 0)
            marker.lineTo(-radius * 0.65, wing)
            marker.closeSubpath()
            painter.setBrush(_C_CAR)
            painter.setPen(QPen(QColor(255, 255, 255, 170), 0.8))
            painter.drawPath(marker)
            painter.restore()
            return

        painter.setBrush(_C_CAR)
        painter.setPen(QPen(QColor(255, 255, 255, 170), 1))
        painter.drawEllipse(point, radius, radius)

    def _draw_label(self, painter, rect):
        font_sz = max(6, int(rect.height() * 0.065))
        font = QFont(_FONT_FAMILIES)
        font.setPointSize(font_sz)
        font.setWeight(QFont.Weight.Medium)
        painter.setFont(font)
        painter.setPen(QPen(_C_LABEL))
        painter.drawText(
            rect.adjusted(10, 8, -10, -8),
            Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignTop,
            "GPS",
        )

    def _draw_speedometer(self, painter, rect):
        width = max(28.0, rect.width() * 0.27 * self._speedometer_scale)
        height = max(19.0, rect.height() * 0.17 * self._speedometer_scale)
        margin = max(8.0, rect.width() * 0.055)
        badge = QRectF(
            rect.right() - width - margin,
            rect.bottom() - height - margin,
            width,
            height,
        )

        painter.setPen(QPen(QColor(0, 0, 0, 55), 1))
        painter.setBrush(QColor(245, 246, 247, 235))
        painter.drawRoundedRect(badge, T.RADIUS_MD, T.RADIUS_MD)

        painter.setPen(QPen(QColor(255, 255, 255, 130), 1))
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawRoundedRect(badge.adjusted(1, 1, -1, -1), T.RADIUS_MD - 1, T.RADIUS_MD - 1)

        speed_text = "--" if self._speed is None else f"{int(round(self._speed))}"
        speed_font = QFont(_FONT_FAMILIES)
        speed_font.setPointSize(max(8, int(height * 0.45)))
        speed_font.setWeight(QFont.Weight.Bold)
        painter.setFont(speed_font)
        painter.setPen(QPen(QColor("#202124")))

        speed_rect = badge.adjusted(3, 1, -3, -height * 0.33)
        painter.drawText(speed_rect, Qt.AlignmentFlag.AlignCenter, speed_text)

        label = self._speed_label.strip()
        if label:
            label_font = QFont(_FONT_FAMILIES)
            label_font.setPointSize(max(4, int(height * 0.22)))
            label_font.setWeight(QFont.Weight.Medium)
            painter.setFont(label_font)
            painter.setPen(QPen(QColor("#5f6368")))
            label_rect = badge.adjusted(4, height * 0.56, -4, -1)
            painter.drawText(label_rect, Qt.AlignmentFlag.AlignCenter, label)

    def _mapped_visible_points(self, plot_rect):
        return [
            point
            for point in (self._mapped_point(int(idx), plot_rect) for idx in self._visible_indices)
            if point is not None
        ]

    def _mapped_point(self, idx, plot_rect):
        if idx is None or self._x_data is None or self._y_data is None or self._map_bounds is None:
            return None
        if idx < 0 or idx >= len(self._x_data):
            return None

        x_min, y_min, max_range = self._map_bounds
        x = (float(self._x_data[idx]) - x_min) / max_range
        y = (float(self._y_data[idx]) - y_min) / max_range
        return QPointF(
            plot_rect.left() + x * plot_rect.width(),
            plot_rect.bottom() - y * plot_rect.height(),
        )

    def _heading_angle(self, plot_rect):
        if self._current_index is None or len(self._visible_indices) < 2:
            return None

        visible = self._visible_indices
        current_pos = int(np.argmin(np.abs(visible - self._current_index)))
        prev_idx = int(visible[max(0, current_pos - 1)])
        next_idx = int(visible[min(len(visible) - 1, current_pos + 1)])
        if prev_idx == next_idx:
            return None

        prev_point = self._mapped_point(prev_idx, plot_rect)
        next_point = self._mapped_point(next_idx, plot_rect)
        if prev_point is None or next_point is None:
            return None

        dx = next_point.x() - prev_point.x()
        dy = next_point.y() - prev_point.y()
        if abs(dx) < 0.01 and abs(dy) < 0.01:
            return None

        return math.degrees(math.atan2(dy, dx))

    def _path_from_points(self, points):
        path = QPainterPath(points[0])
        for point in points[1:]:
            path.lineTo(point)
        return path

    def _split_point_segments(self, points):
        if len(points) < 2:
            return [points]

        distances = []
        for prev, current in zip(points, points[1:]):
            distances.append(math.hypot(current.x() - prev.x(), current.y() - prev.y()))

        positive_distances = [distance for distance in distances if distance > 0.01]
        if not positive_distances:
            return [points]

        median_step = float(np.median(positive_distances))
        threshold = max(7.0, median_step * 4.0)

        segments = []
        current_segment = [points[0]]
        for point, distance in zip(points[1:], distances):
            if distance > threshold and len(current_segment) >= 2:
                segments.append(current_segment)
                current_segment = [point]
            else:
                current_segment.append(point)

        if current_segment:
            segments.append(current_segment)

        return segments
