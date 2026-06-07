from PyQt6.QtWidgets import QWidget, QSizePolicy
from PyQt6.QtCore import Qt, pyqtSignal, QRectF, QPointF
from PyQt6.QtGui import QPainter, QColor, QPen, QBrush

import utils.theme as T


class RangeSlider(QWidget):
    range_changed = pyqtSignal(int, int)
    range_change_finished = pyqtSignal(int, int)
    playhead_moved = pyqtSignal(int)
    playhead_change_finished = pyqtSignal(int)
    playhead_pressed = pyqtSignal()
    playhead_released = pyqtSignal()

    _TRACK_H = 4
    _HANDLE_R = 6
    _PLAYHEAD_W = 2
    _PADDING = 12

    def __init__(self, parent=None):
        super().__init__(parent)
        self._minimum = 0
        self._maximum = 100
        self._start_value = 0
        self._end_value = 100
        self._playhead_value = 0
        self._drag_mode = None
        self._drag_origin_value = None
        self._hover_mode = None

        self.setMinimumHeight(28)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.setMouseTracking(True)

        # Colors derived from theme
        self._track_color = QColor(T.BORDER_SUBTLE)
        self._range_color = QColor(T.ACCENT)
        self._handle_color = QColor(T.TEXT_PRIMARY)
        self._playhead_color = QColor(T.DATA_CYAN)

    # ------------------------------------------------------------------ API
    def setRange(self, minimum, maximum):
        self._minimum = int(minimum)
        self._maximum = int(maximum)
        if self._minimum > self._maximum:
            self._minimum, self._maximum = self._maximum, self._minimum
        self.setValues(self._start_value, self._end_value)

    def setValues(self, start, end):
        start = int(start)
        end = int(end)
        if start > end:
            start, end = end, start
        start = max(self._minimum, min(self._maximum, start))
        end = max(self._minimum, min(self._maximum, end))
        if end < start:
            end = start
        changed = (start != self._start_value) or (end != self._end_value)
        self._start_value = start
        self._end_value = end
        self._playhead_value = max(self._minimum, min(self._maximum, self._playhead_value))
        if changed:
            self.range_changed.emit(self._start_value, self._end_value)
        self.update()

    def setStartValue(self, value):
        self.setValues(value, self._end_value)

    def setEndValue(self, value):
        self.setValues(self._start_value, value)

    def setPlayheadValue(self, value):
        value = int(value)
        value = max(self._minimum, min(self._maximum, value))
        if value == self._playhead_value:
            return
        self._playhead_value = value
        self.update()

    def startValue(self):
        return self._start_value

    def endValue(self):
        return self._end_value

    def playheadValue(self):
        return self._playhead_value

    # ------------------------------------------------------------------ Geometry
    def _track_rect(self) -> QRectF:
        cy = self.height() / 2
        left = self._PADDING
        right = self.width() - self._PADDING
        return QRectF(left, cy - self._TRACK_H / 2, right - left, self._TRACK_H)

    def _value_to_pos(self, value: int) -> float:
        track = self._track_rect()
        if self._maximum == self._minimum:
            return track.left()
        ratio = (value - self._minimum) / (self._maximum - self._minimum)
        return track.left() + ratio * track.width()

    def _pos_to_value(self, x: float) -> int:
        track = self._track_rect()
        if track.width() <= 0:
            return self._minimum
        ratio = (x - track.left()) / track.width()
        value = self._minimum + ratio * (self._maximum - self._minimum)
        return int(round(max(self._minimum, min(self._maximum, value))))

    def _hit_test(self, pos_x: float) -> str | None:
        h_thresh = self._HANDLE_R + 5
        p_thresh = self._HANDLE_R + 3
        start_x = self._value_to_pos(self._start_value)
        end_x = self._value_to_pos(self._end_value)
        play_x = self._value_to_pos(self._playhead_value)

        start_hit = abs(pos_x - start_x) <= h_thresh
        end_hit = abs(pos_x - end_x) <= h_thresh
        if start_hit and end_hit and self._start_value == self._end_value:
            if pos_x < start_x:
                return "start"
            if pos_x > end_x:
                return "end"
            return "range"

        targets = (
            ("start", start_x, h_thresh, 0),
            ("end", end_x, h_thresh, 1),
            ("playhead", play_x, p_thresh, 2),
        )

        candidates = []
        for mode, target_x, threshold, priority in targets:
            distance = abs(pos_x - target_x)
            if distance <= threshold:
                candidates.append((distance, priority, mode))
        if not candidates:
            return None
        return min(candidates)[2]

    # ------------------------------------------------------------------ Mouse
    def mousePressEvent(self, a0):
        if a0.button() != Qt.MouseButton.LeftButton:
            return
        pos_x = a0.position().x()
        hit = self._hit_test(pos_x)
        if hit == "start":
            self._drag_mode = "start"
        elif hit == "end":
            self._drag_mode = "end"
        elif hit == "range":
            self._drag_mode = "range"
            self._drag_origin_value = self._pos_to_value(pos_x)
        elif hit == "playhead":
            self._drag_mode = "playhead"
            self.playhead_pressed.emit()
        else:
            value = self._pos_to_value(pos_x)
            self.setPlayheadValue(value)
            self.playhead_pressed.emit()
            self.playhead_moved.emit(self._playhead_value)
            self.playhead_change_finished.emit(self._playhead_value)
            self.playhead_released.emit()
        self.update()

    def mouseMoveEvent(self, a0):
        pos_x = a0.position().x()
        # Update hover state for cursor feedback
        old_hover = self._hover_mode
        self._hover_mode = self._hit_test(pos_x) if not self._drag_mode else self._drag_mode
        if old_hover != self._hover_mode:
            self.update()

        if not self._drag_mode:
            cursor = (
                Qt.CursorShape.SizeHorCursor
                if self._hover_mode in ("start", "end", "range", "playhead")
                else Qt.CursorShape.ArrowCursor
            )
            self.setCursor(cursor)
            return

        value = self._pos_to_value(pos_x)
        if self._drag_mode == "range":
            if self._drag_origin_value is None:
                self._drag_origin_value = value
            if value < self._drag_origin_value:
                self._drag_mode = "start"
            elif value > self._drag_origin_value:
                self._drag_mode = "end"
            else:
                return

        if self._drag_mode == "start":
            self.setStartValue(value)
        elif self._drag_mode == "end":
            self.setEndValue(value)
        elif self._drag_mode == "playhead":
            self.setPlayheadValue(value)
            self.playhead_moved.emit(self._playhead_value)
        self.update()

    def mouseReleaseEvent(self, a0):
        if a0.button() != Qt.MouseButton.LeftButton:
            return
        if self._drag_mode == "playhead":
            self.playhead_change_finished.emit(self._playhead_value)
            self.playhead_released.emit()
        elif self._drag_mode in ("start", "end"):
            self.range_change_finished.emit(self._start_value, self._end_value)
        elif self._drag_mode == "range":
            self.range_change_finished.emit(self._start_value, self._end_value)
        self._drag_mode = None
        self._drag_origin_value = None
        self.update()

    def leaveEvent(self, a0):
        self._hover_mode = None
        self.setCursor(Qt.CursorShape.ArrowCursor)
        self.update()

    # ------------------------------------------------------------------ Paint
    def paintEvent(self, a0):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)

        track = self._track_rect()
        cy = track.center().y()

        # Track background
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QBrush(self._track_color))
        painter.drawRoundedRect(track, 2, 2)

        # Selected range fill
        start_x = self._value_to_pos(self._start_value)
        end_x = self._value_to_pos(self._end_value)
        range_rect = QRectF(start_x, track.top(), end_x - start_x, track.height())
        range_color = QColor(self._range_color)
        painter.setBrush(QBrush(range_color))
        painter.drawRoundedRect(range_rect, 2, 2)

        # Range handles
        for hx, mode in ((start_x, "start"), (end_x, "end")):
            hovered = self._hover_mode == mode or self._drag_mode == mode
            r = self._HANDLE_R + (1 if hovered else 0)
            color = QColor(self._range_color) if hovered else QColor(self._handle_color)
            painter.setBrush(QBrush(color))
            painter.setPen(QPen(QColor(T.BG_APP), 2))
            painter.drawEllipse(QPointF(hx, cy), r, r)

        # Playhead line — taller than track, subtle glow cap
        play_x = self._value_to_pos(self._playhead_value)
        ph_top = track.top() - 7
        ph_bottom = track.bottom() + 7
        hovered_ph = self._hover_mode == "playhead" or self._drag_mode == "playhead"

        # Thin line
        pen = QPen(self._playhead_color, self._PLAYHEAD_W)
        pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        painter.setPen(pen)
        painter.drawLine(int(play_x), int(ph_top), int(play_x), int(ph_bottom))

        # Small circle cap at top
        ph_r = 4 if hovered_ph else 3
        painter.setBrush(QBrush(self._playhead_color))
        painter.setPen(Qt.PenStyle.NoPen)
        painter.drawEllipse(QPointF(play_x, ph_top), ph_r, ph_r)
