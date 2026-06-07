"""
Motorsport-style combined RPM / Speed gauge overlay widget.

Visual design mirrors the Motorsport digital instrument cluster:
  - Outer segmented shift-light ring (10 segments, symmetric around top)
      · 3 outer segments each side  → yellow  (RPM < 8 000)
      · 1 mid segment each side     → orange  (RPM ≥ 8 000)
      · 2 centre segments           → red + flashing (RPM ≥ 10 000)
  - Full RPM arc scale (210° → -30°, 240° sweep) with yellow ticks
    Labels in RPM × 100 units: 0, 20, 40, 60, 80, 100, 120, 140 …
  - Centre digital readout: GPS speed (large) + "km/h" unit
  - Bottom label: "RPM × 100"
  - Orange needle driven by RPM with smooth animation
  - Fully scalable — all geometry is relative to widget size

Public API
----------
set_rpm(value)          Animate needle to new RPM value.
set_rpm_immediate(value, frame_time=None)
                        Set RPM directly for deterministic export rendering.
set_speed(value)        Update digital speed readout.
set_max_rpm(value)      Configure RPM scale upper limit (default 15 000).
set_background(color, opacity)  Standard overlay background interface.

Qt-animatable property: needleAngle (float, degrees CCW from 3-o'clock).
"""

import math

from PyQt6.QtCore import (
    Qt,
    QPropertyAnimation,
    QEasingCurve,
    QTimer,
    pyqtProperty,
    QSize,
    QRectF,
)
from PyQt6.QtGui import (
    QPainter,
    QColor,
    QPen,
    QBrush,
    QFont,
    QRadialGradient,
    QLinearGradient,
    QPainterPath,
)
from PyQt6.QtWidgets import QWidget

import utils.theme as T


# ---------------------------------------------------------------------------
# Geometry constants — all fractions of the gauge radius
# ---------------------------------------------------------------------------
_SEG_OUTER = 0.97  # segment ring outer edge
_SEG_INNER = 0.86  # segment ring inner edge
_TICK_OUTER = 0.83  # tick mark outer radius
_TICK_MAJOR_L = 0.09  # major tick length
_TICK_MINOR_L = 0.045  # minor tick length
_LABEL_FRAC = 0.69  # label centre radius
_NEEDLE_LEN = 0.70  # needle tip radius
_NEEDLE_BASE_W = 0.022  # needle base half-width
_HUB_FRAC = 0.055  # centre hub radius
_CENTER_FRAC = 0.46  # inner digital display circle radius

# ---------------------------------------------------------------------------
# RPM needle arc  (Qt degrees: CCW from 3-o'clock)
#   start 210°  →  span -240° (clockwise)  →  ends at -30° (= 330°)
#   symmetric around the top (90°)
# ---------------------------------------------------------------------------
_ARC_START = 210  # needle at 0 RPM
_ARC_SPAN = -240  # total clockwise sweep

# ---------------------------------------------------------------------------
# RPM tick scale covers the same arc
# ---------------------------------------------------------------------------
_RPM_SCALE_START = _ARC_START
_RPM_SCALE_SPAN = _ARC_SPAN

# ---------------------------------------------------------------------------
# Shift-light ring
#   Centred at 90° (top), symmetric around vertical axis.
#   Arc from 160° → 20°  (140° total, clockwise).
#   10 segments, 5 per side, meeting in the middle.
# ---------------------------------------------------------------------------
_SEG_RING_START = 160  # leftmost segment centre angle (Qt CCW)
_SEG_RING_SPAN = -140  # clockwise sweep to rightmost
_NUM_SEGMENTS = 10

# Each slot occupies 140 / 10 = 14° ; segment body is 10°, gap 4°
_SEG_SLOT_DEG = abs(_SEG_RING_SPAN) / _NUM_SEGMENTS  # 14°
_SEG_BODY_DEG = _SEG_SLOT_DEG - 4.0  # 10°

# Segment roles (0 = leftmost, 9 = rightmost)
#   0,1,2   left  outer  → yellow / unlit
#   3       left  mid    → orange / unlit
#   4,5     centre       → red + flash / unlit
#   6       right mid    → orange / unlit
#   7,8,9   right outer  → yellow / unlit
_SEG_YELLOW_IDX = {0, 1, 2, 7, 8, 9}
_SEG_ORANGE_IDX = {3, 6}
_SEG_RED_IDX = {4, 5}
_SEG_YELLOW_PAIRS = ((0, 9), (1, 8), (2, 7))

# RPM thresholds
_RPM_YELLOW = 7000  # yellow lights start from first lit segment
_RPM_ORANGE = 8000  # orange pair lights up
_RPM_FLASH = 10000  # centre pair turns red + starts flashing

# Colors
_C_SEG_OFF = QColor(T.INSTRUMENT_SEGMENT_OFF)
_C_SEG_YELLOW = QColor(T.INSTRUMENT_SHIFT_YELLOW)
_C_SEG_ORANGE = QColor(T.INSTRUMENT_SHIFT_ORANGE)
_C_SEG_RED = QColor(T.INSTRUMENT_SHIFT_RED)
_C_RPM_TICK = QColor(T.INSTRUMENT_WARM_TICK)
_C_RPM_LABEL = QColor(T.INSTRUMENT_WARM_LABEL)
_C_NEEDLE_BASE = QColor(T.INSTRUMENT_NEEDLE_ORANGE)
_C_HUB_OUTER = QColor(T.INSTRUMENT_HUB_OUTER)
_C_HUB_INNER = QColor(T.INSTRUMENT_DIAL_MID)
_C_SPEED_NUM = QColor(T.INSTRUMENT_PRIMARY_VALUE)
_C_UNIT = QColor(T.INSTRUMENT_SECONDARY_LABEL)
_C_RPM_UNIT_LBL = QColor(T.INSTRUMENT_MUTED_LABEL)

# Font stack (no unavailable families that slow Qt down)
_FONT_FAMILIES = ["Inter", "Helvetica Neue", "Arial"]


def _point_on_circle(cx, cy, r, angle_deg):
    """(x, y) on a circle — angle in Qt degrees (CCW from 3-o'clock)."""
    rad = math.radians(angle_deg)
    return cx + r * math.cos(rad), cy - r * math.sin(rad)


class GaugeOverlay(QWidget):
    """Motorsport-inspired RPM + Speed circular gauge."""

    def __init__(self, parent=None):
        super().__init__(parent)

        self._rpm = 0.0
        self._min_rpm = 0
        self._max_rpm = 12000
        self._minor_tick_rpm = 250
        self._major_tick_rpm = 1000
        self._label_divisor = 1000
        self._speed = 0
        self._speed_unit_text = "km/h"
        self._rpm_label_text = "RPM \u00d7 100"
        self._shift_lights_enabled = True
        self._shift_start_rpm = _RPM_YELLOW
        self._shift_end_rpm = _RPM_FLASH
        self._shift_yellow_color = QColor(_C_SEG_YELLOW)
        self._shift_orange_color = QColor(_C_SEG_ORANGE)
        self._shift_red_color = QColor(_C_SEG_RED)

        self._needle_angle = float(_ARC_START)

        self._bg_color = QColor(20, 20, 20)
        self._bg_opacity = 0.0
        self._font_cache = {}
        self._paint_resource_cache = {}

        # Flash state for redline segments
        self._flash_on = True
        self._flash_timer = QTimer(self)
        self._flash_timer.setInterval(100)  # 10 Hz
        self._flash_timer.timeout.connect(self._on_flash_tick)

        # Needle animation
        self._animation = QPropertyAnimation(self, b"needleAngle")
        self._animation.setDuration(120)
        self._animation.setEasingCurve(QEasingCurve.Type.OutQuad)

        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setMinimumSize(160, 160)

    # ---------------------------------------------------------------- Property
    @pyqtProperty(float)
    def needleAngle(self):
        return self._needle_angle

    @needleAngle.setter
    def needleAngle(self, value):
        self._needle_angle = value
        self.update()

    # ---------------------------------------------------------------- Flash timer
    def _on_flash_tick(self):
        self._flash_on = not self._flash_on
        self.update()

    # ---------------------------------------------------------------- Public API
    def set_rpm(self, value):
        self._rpm = self._clamp_rpm(value)
        target_angle = self._angle_for_rpm(self._rpm)
        self._animation.stop()
        self._animation.setStartValue(self._needle_angle)
        self._animation.setEndValue(target_angle)
        self._animation.start()

        # Start / stop flash timer based on threshold
        if self._shift_lights_enabled and self._rpm >= self._shift_end_rpm:
            if not self._flash_timer.isActive():
                self._flash_timer.start()
        else:
            if self._flash_timer.isActive():
                self._flash_timer.stop()
            self._flash_on = True

        self.update()

    def set_rpm_immediate(self, value, frame_time=None):
        self._rpm = self._clamp_rpm(value)
        self._animation.stop()
        self._needle_angle = self._angle_for_rpm(self._rpm)
        if self._flash_timer.isActive():
            self._flash_timer.stop()

        if self._shift_lights_enabled and self._rpm >= self._shift_end_rpm:
            if frame_time is None:
                self._flash_on = True
            else:
                try:
                    phase_time = float(frame_time)
                except (TypeError, ValueError):
                    phase_time = 0.0
                if not math.isfinite(phase_time):
                    phase_time = 0.0
                self._flash_on = int(phase_time * 10) % 2 == 0
        else:
            self._flash_on = True

        self.update()

    def set_speed(self, value):
        self._speed = max(0, int(round(float(value)))) if value is not None else 0
        self.update()

    def set_max_rpm(self, value):
        self.set_rpm_range(self._min_rpm, value)

    def set_rpm_range(self, min_rpm, max_rpm):
        self._min_rpm = max(0, int(min_rpm))
        self._max_rpm = max(self._min_rpm + 100, int(max_rpm))
        self._rpm = max(float(self._min_rpm), min(self._rpm, self._max_rpm))
        self._shift_start_rpm = min(self._shift_start_rpm, self._max_rpm - 1)
        self._shift_end_rpm = min(
            max(self._shift_end_rpm, self._shift_start_rpm + 1), self._max_rpm
        )
        self._needle_angle = self._angle_for_rpm(self._rpm)
        self.update()

    def set_tick_steps(self, minor_rpm, major_rpm):
        self._minor_tick_rpm = max(1, int(minor_rpm))
        self._major_tick_rpm = max(self._minor_tick_rpm, int(major_rpm))
        self.update()

    def set_label_divisor(self, divisor):
        self._label_divisor = max(1, int(divisor))
        self.update()

    def set_background(self, color, opacity):
        self._bg_color = color
        self._bg_opacity = max(0.0, min(1.0, opacity))
        self.update()

    def set_speed_unit_text(self, text):
        self._speed_unit_text = text if text else "km/h"
        self.update()

    def set_rpm_label_text(self, text):
        self._rpm_label_text = text if text else "RPM \u00d7 100"
        self.update()

    def set_shift_lights_enabled(self, enabled):
        self._shift_lights_enabled = bool(enabled)
        if not self._shift_lights_enabled and self._flash_timer.isActive():
            self._flash_timer.stop()
        self._flash_on = True
        self.update()

    def set_shift_range(self, start_rpm, end_rpm):
        start = max(0, int(start_rpm))
        end = max(start + 1, int(end_rpm))
        self._shift_start_rpm = min(start, self._max_rpm - 1)
        self._shift_end_rpm = min(max(end, self._shift_start_rpm + 1), self._max_rpm)
        self.update()

    def set_shift_colors(self, yellow=None, orange=None, red=None):
        if yellow is not None:
            self._shift_yellow_color = QColor(yellow)
        if orange is not None:
            self._shift_orange_color = QColor(orange)
        if red is not None:
            self._shift_red_color = QColor(red)
        self.update()

    # ---------------------------------------------------------------- Size hints
    def sizeHint(self):
        return QSize(300, 300)

    def minimumSizeHint(self):
        return QSize(160, 160)

    def heightForWidth(self, width):
        return width

    def hasHeightForWidth(self):
        return True

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._paint_resource_cache.clear()

    # ---------------------------------------------------------------- Geometry helpers
    def _geometry(self):
        w, h = self.width(), self.height()
        side = min(w, h)
        cx = w / 2.0
        cy = h / 2.0
        radius = side / 2.0 - 4
        return cx, cy, radius

    def _angle_for_rpm(self, rpm: float) -> float:
        rpm_span = max(1.0, self._max_rpm - self._min_rpm)
        ratio = max(0.0, min(1.0, (rpm - self._min_rpm) / rpm_span))
        return _ARC_START + ratio * _ARC_SPAN

    def _cached_font(self, point_size, weight):
        key = (int(point_size), weight)
        if key not in self._font_cache:
            font = QFont(_FONT_FAMILIES)
            font.setPointSize(key[0])
            font.setWeight(weight)
            self._font_cache[key] = font
        return self._font_cache[key]

    def _background_gradients(self, cx, cy, r):
        key = ("background", round(cx, 2), round(cy, 2), round(r, 2), self._shift_lights_enabled)
        if key not in self._paint_resource_cache:
            outer_r = r if self._shift_lights_enabled else r * _SEG_INNER
            dial_r = r * 0.84 if self._shift_lights_enabled else outer_r * 0.98

            outer_grad = QRadialGradient(cx, cy, outer_r)
            outer_grad.setColorAt(0.00, QColor(T.INSTRUMENT_GLASS_TOP))
            outer_grad.setColorAt(0.82, QColor(T.INSTRUMENT_GLASS_MID))
            outer_grad.setColorAt(0.92, QColor(T.INSTRUMENT_GLASS_DARK))
            outer_grad.setColorAt(1.00, QColor(T.INSTRUMENT_GLASS_EDGE))

            dial_grad = QRadialGradient(cx, cy - r * 0.1, dial_r * 0.6)
            dial_grad.setColorAt(0.0, QColor(T.INSTRUMENT_DIAL_TOP))
            dial_grad.setColorAt(0.5, QColor(T.INSTRUMENT_DIAL_MID))
            dial_grad.setColorAt(1.0, QColor(T.INSTRUMENT_DIAL_DARK))

            self._paint_resource_cache[key] = (outer_r, dial_r, outer_grad, dial_grad)
        return self._paint_resource_cache[key]

    def _vignette_gradient(self, cx, cy, r):
        key = ("vignette", round(cx, 2), round(cy, 2), round(r, 2), self._shift_lights_enabled)
        if key not in self._paint_resource_cache:
            vig_r = r * 0.84 if self._shift_lights_enabled else r * _SEG_INNER
            grad = QRadialGradient(cx, cy, vig_r)
            grad.setColorAt(0.75, QColor(0, 0, 0, 0))
            grad.setColorAt(1.00, QColor(0, 0, 0, 120))
            self._paint_resource_cache[key] = (vig_r, grad)
        return self._paint_resource_cache[key]

    def _needle_resources(self, r):
        key = ("needle", round(r, 2))
        if key not in self._paint_resource_cache:
            needle_len = r * _NEEDLE_LEN
            base_hw = r * _NEEDLE_BASE_W

            path = QPainterPath()
            path.moveTo(needle_len, 0)
            path.lineTo(base_hw * 0.3, -base_hw)
            path.lineTo(-r * _HUB_FRAC * 0.6, -base_hw * 0.5)
            path.lineTo(-r * _HUB_FRAC * 0.6, base_hw * 0.5)
            path.lineTo(base_hw * 0.3, base_hw)
            path.closeSubpath()

            body_grad = QLinearGradient(0, -base_hw, 0, base_hw)
            body_grad.setColorAt(0.00, QColor(T.INSTRUMENT_NEEDLE_LIGHT))
            body_grad.setColorAt(0.35, _C_NEEDLE_BASE)
            body_grad.setColorAt(0.65, _C_NEEDLE_BASE)
            body_grad.setColorAt(1.00, QColor(T.INSTRUMENT_NEEDLE_DARK))

            highlight_grad = QLinearGradient(0, 0, needle_len * 0.8, 0)
            highlight_grad.setColorAt(0.0, QColor(255, 255, 255, 90))
            highlight_grad.setColorAt(1.0, QColor(255, 255, 255, 0))

            stripe = QPainterPath()
            stripe.moveTo(needle_len * 0.05, -base_hw * 0.15)
            stripe.lineTo(needle_len * 0.75, -base_hw * 0.50)
            stripe.lineTo(needle_len * 0.75, -base_hw * 0.15)
            stripe.lineTo(needle_len * 0.05, 0)
            stripe.closeSubpath()

            self._paint_resource_cache[key] = (path, body_grad, stripe, highlight_grad)
        return self._paint_resource_cache[key]

    def _hub_gradient(self, cx, cy, r, hub_r):
        key = ("hub", round(cx, 2), round(cy, 2), round(r, 2))
        if key not in self._paint_resource_cache:
            grad = QRadialGradient(cx - hub_r * 0.3, cy - hub_r * 0.3, hub_r * 1.2)
            grad.setColorAt(0.0, _C_HUB_OUTER)
            grad.setColorAt(1.0, _C_HUB_INNER)
            self._paint_resource_cache[key] = grad
        return self._paint_resource_cache[key]

    def _center_gradient(self, cx, cy, center_r):
        key = ("center", round(cx, 2), round(cy, 2), round(center_r, 2))
        if key not in self._paint_resource_cache:
            grad = QRadialGradient(cx, cy, center_r)
            grad.setColorAt(0.0, QColor(T.INSTRUMENT_GLASS_TOP))
            grad.setColorAt(0.7, QColor(T.INSTRUMENT_GLASS_MID))
            grad.setColorAt(1.0, QColor(T.INSTRUMENT_CENTER_DARK))
            self._paint_resource_cache[key] = grad
        return self._paint_resource_cache[key]

    def _clamp_rpm(self, value):
        return max(float(self._min_rpm), min(float(value), self._max_rpm))

    # ---------------------------------------------------------------- Paint
    def paintEvent(self, a0):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setRenderHint(QPainter.RenderHint.TextAntialiasing)

        cx, cy, r = self._geometry()

        self._draw_background(painter, cx, cy, r)
        self._draw_segment_ring(painter, cx, cy, r)
        self._draw_rpm_scale(painter, cx, cy, r)
        self._draw_vignette(painter, cx, cy, r)
        self._draw_needle(painter, cx, cy, r)
        self._draw_center_display(painter, cx, cy, r)

    # ---------------------------------------------------------------- Layer: background
    def _draw_background(self, painter: QPainter, cx, cy, r):
        outer_r, dial_r, outer_grad, dial_grad = self._background_gradients(cx, cy, r)

        # Outer bezel
        painter.setBrush(QBrush(outer_grad))
        painter.setPen(Qt.PenStyle.NoPen)
        painter.drawEllipse(QRectF(cx - outer_r, cy - outer_r, outer_r * 2, outer_r * 2))

        # Inner dial surface
        painter.setBrush(QBrush(dial_grad))
        painter.setPen(Qt.PenStyle.NoPen)
        painter.drawEllipse(QRectF(cx - dial_r, cy - dial_r, dial_r * 2, dial_r * 2))

    # ---------------------------------------------------------------- Layer: shift-light ring
    def _draw_segment_ring(self, painter: QPainter, cx, cy, r):
        if not self._shift_lights_enabled:
            return

        outer_r = r * _SEG_OUTER
        inner_r = r * _SEG_INNER
        thickness = outer_r - inner_r
        mid_r = (outer_r + inner_r) / 2.0

        rpm = self._rpm
        shift_span = max(1.0, self._shift_end_rpm - self._shift_start_rpm)
        orange_rpm = self._shift_start_rpm + shift_span * 0.70

        for i in range(_NUM_SEGMENTS):
            # Centre angle of this segment (clockwise from _SEG_RING_START)
            seg_centre_deg = _SEG_RING_START - i * _SEG_SLOT_DEG - _SEG_BODY_DEG / 2.0
            seg_centre_deg = 68 - i * _SEG_SLOT_DEG - _SEG_BODY_DEG / 2.0

            # Determine color based on segment role and current RPM
            if i in _SEG_RED_IDX:
                if rpm >= self._shift_end_rpm:
                    color = self._shift_red_color if self._flash_on else _C_SEG_OFF
                else:
                    color = _C_SEG_OFF
            elif i in _SEG_ORANGE_IDX:
                color = self._shift_orange_color if rpm >= orange_rpm else _C_SEG_OFF
            else:
                # Yellow segments: light up progressively with RPM
                # 6 yellow segs total. Map start...orange threshold to 0...6 lit.
                yellow_frac = (rpm - self._shift_start_rpm) / max(
                    1.0, orange_rpm - self._shift_start_rpm
                )
                yellow_frac = max(0.0, min(1.0, yellow_frac))
                lit_pairs = math.ceil(yellow_frac * len(_SEG_YELLOW_PAIRS))
                lit_segments = set()
                for pair in _SEG_YELLOW_PAIRS[:lit_pairs]:
                    lit_segments.update(pair)
                color = self._shift_yellow_color if i in lit_segments else _C_SEG_OFF

            # Draw rounded rect in rotated local space
            seg_w = 2.0 * math.pi * mid_r * (_SEG_BODY_DEG / 360.0)
            seg_h = thickness * 0.82
            rect = QRectF(-seg_w / 2.0, -mid_r - seg_h / 2.0, seg_w, seg_h)
            corner_r = seg_h * 0.35

            painter.save()
            painter.translate(cx, cy)
            painter.rotate(-seg_centre_deg)  # Qt rotate CW in screen space
            painter.setBrush(QBrush(color))
            painter.setPen(Qt.PenStyle.NoPen)
            painter.drawRoundedRect(rect, corner_r, corner_r)
            painter.restore()

    # ---------------------------------------------------------------- Layer: RPM scale
    def _draw_rpm_scale(self, painter: QPainter, cx, cy, r):
        """
        Full-arc RPM scale, 210° → -30° (240° CW sweep).
        Labels show RPM ÷ 1000. Tick density is user-configurable.
        """
        tick_outer = r * _TICK_OUTER
        major_len = r * _TICK_MAJOR_L
        minor_len = r * _TICK_MINOR_L

        step_minor_rpm = self._minor_tick_rpm
        rpm_span = self._max_rpm - self._min_rpm
        tick_values = list(range(self._min_rpm, self._max_rpm, step_minor_rpm))
        if not tick_values or tick_values[-1] != self._max_rpm:
            tick_values.append(self._max_rpm)

        label_font_sz = max(7, int(r * 0.075))
        label_font = self._cached_font(label_font_sz, QFont.Weight.Medium)
        for rpm_val in tick_values:
            frac = (rpm_val - self._min_rpm) / max(1, rpm_span)
            angle_deg = _RPM_SCALE_START + frac * _RPM_SCALE_SPAN

            is_major = (
                rpm_val == self._min_rpm
                or rpm_val == self._max_rpm
                or rpm_val % self._major_tick_rpm == 0
            )
            tick_len = major_len if is_major else minor_len
            tick_inner = tick_outer - tick_len

            x0, y0 = _point_on_circle(cx, cy, tick_outer, angle_deg)
            x1, y1 = _point_on_circle(cx, cy, tick_inner, angle_deg)

            pw = max(0.8, r * 0.008) if is_major else max(0.5, r * 0.005)
            pen = QPen(_C_RPM_TICK, pw)
            pen.setCapStyle(Qt.PenCapStyle.RoundCap)
            painter.setPen(pen)
            painter.drawLine(int(x0), int(y0), int(x1), int(y1))

            if is_major:
                label_value = rpm_val / self._label_divisor
                text = f"{label_value:g}" if self._label_divisor != 1 else str(rpm_val)
                label_r = r * _LABEL_FRAC
                lx, ly = _point_on_circle(cx, cy, label_r, angle_deg)
                painter.setFont(label_font)
                painter.setPen(QPen(_C_RPM_LABEL))
                fm = painter.fontMetrics()
                tw = fm.horizontalAdvance(text)
                th = fm.height()
                painter.drawText(int(lx - tw / 2), int(ly + th / 3), text)

    # ---------------------------------------------------------------- Layer: vignette
    def _draw_vignette(self, painter: QPainter, cx, cy, r):
        vig_r, grad = self._vignette_gradient(cx, cy, r)
        painter.setBrush(QBrush(grad))
        painter.setPen(Qt.PenStyle.NoPen)
        painter.drawEllipse(QRectF(cx - vig_r, cy - vig_r, vig_r * 2, vig_r * 2))

    # ---------------------------------------------------------------- Layer: needle
    def _draw_needle(self, painter: QPainter, cx, cy, r):
        path, grad, stripe, highlight = self._needle_resources(r)

        painter.save()
        painter.translate(cx, cy)
        painter.rotate(-self._needle_angle)

        # Shadow
        painter.save()
        painter.translate(2, 3)
        painter.setBrush(QBrush(QColor(0, 0, 0, 80)))
        painter.setPen(Qt.PenStyle.NoPen)
        painter.drawPath(path)
        painter.restore()

        # Body
        painter.setBrush(QBrush(grad))
        painter.setPen(Qt.PenStyle.NoPen)
        painter.drawPath(path)

        # Highlight strip
        painter.setBrush(QBrush(highlight))
        painter.drawPath(stripe)

        painter.restore()

        # Hub
        hub_r = r * _HUB_FRAC
        hub_grad = self._hub_gradient(cx, cy, r, hub_r)
        painter.setBrush(QBrush(hub_grad))
        painter.setPen(QPen(QColor(T.INSTRUMENT_HUB_BORDER), max(0.5, r * 0.006)))
        painter.drawEllipse(QRectF(cx - hub_r, cy - hub_r, hub_r * 2, hub_r * 2))

        dot_r = hub_r * 0.30
        painter.setBrush(QBrush(QColor(120, 120, 120, 160)))
        painter.setPen(Qt.PenStyle.NoPen)
        painter.drawEllipse(
            QRectF(
                cx - hub_r * 0.45 - dot_r,
                cy - hub_r * 0.45 - dot_r,
                dot_r * 2,
                dot_r * 2,
            )
        )

    # ---------------------------------------------------------------- Layer: center display
    def _draw_center_display(self, painter: QPainter, cx, cy, r):
        center_r = r * _CENTER_FRAC

        # Background circle
        inner_grad = self._center_gradient(cx, cy, center_r)
        painter.setBrush(QBrush(inner_grad))
        painter.setPen(QPen(QColor(255, 255, 255, 18), max(0.5, r * 0.005)))
        painter.drawEllipse(QRectF(cx - center_r, cy - center_r, center_r * 2, center_r * 2))

        # --- Speed number ---
        speed_str = str(self._speed)
        font_sz = max(10, int(r * 0.28))
        f_spd = self._cached_font(font_sz, QFont.Weight.Bold)
        painter.setFont(f_spd)
        painter.setPen(QPen(_C_SPEED_NUM))

        fm = painter.fontMetrics()
        tw = fm.horizontalAdvance(speed_str)
        gap = max(4, int(r * 0.04))
        unit_font_sz = max(6, int(r * 0.085))

        # Measure unit line height for vertical centring of the block
        f_unit = self._cached_font(unit_font_sz, QFont.Weight.Normal)

        # Temporarily set unit font to measure
        painter.setFont(f_unit)
        fm_unit = painter.fontMetrics()
        unit_h = fm_unit.ascent()
        uw = fm_unit.horizontalAdvance(self._speed_unit_text)

        # Restore speed font for measurement
        painter.setFont(f_spd)
        fm = painter.fontMetrics()
        spd_h = fm.ascent()

        total_h = spd_h + gap + unit_h
        top_y = cy - total_h / 2 + spd_h  # baseline of speed number

        painter.drawText(int(cx - tw / 2), int(top_y), speed_str)
        # print(f"speed_str: {speed_str}")

        # --- "km/h" unit ---
        painter.setFont(f_unit)
        painter.setPen(QPen(_C_UNIT))
        painter.drawText(int(cx - uw / 2), int(top_y + gap + unit_h), self._speed_unit_text)

        # --- "RPM × 100" label at bottom of the inner circle ---
        rpm_lbl_sz = max(5, int(r * 0.065))
        f_rpm_lbl = self._cached_font(rpm_lbl_sz, QFont.Weight.Normal)
        painter.setFont(f_rpm_lbl)
        painter.setPen(QPen(_C_RPM_UNIT_LBL))
        rpm_lbl_text = self._rpm_label_text
        fm3 = painter.fontMetrics()
        lw = fm3.horizontalAdvance(rpm_lbl_text)
        # Place just inside the bottom of the inner circle
        lx = int(cx - lw / 2)
        ly = int(cy + center_r * 0.72)
        painter.drawText(lx, ly, rpm_lbl_text)
