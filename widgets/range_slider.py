from PyQt6.QtWidgets import QWidget, QSizePolicy
from PyQt6.QtCore import Qt, pyqtSignal, QRectF, QPointF
from PyQt6.QtGui import QPainter, QColor, QPen, QBrush


class RangeSlider(QWidget):
    range_changed = pyqtSignal(int, int)
    range_change_finished = pyqtSignal(int, int)
    playhead_moved = pyqtSignal(int)
    playhead_change_finished = pyqtSignal(int)
    playhead_pressed = pyqtSignal()
    playhead_released = pyqtSignal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self._minimum = 0
        self._maximum = 100
        self._start_value = 0
        self._end_value = 100
        self._playhead_value = 0
        self._drag_mode = None

        self._track_height = 6
        self._handle_radius = 7
        self._playhead_width = 2
        self._padding = 10

        self._track_color = QColor("#3a3a3a")
        self._range_color = QColor("#ff6b35")
        self._handle_color = QColor("#f0f0f0")
        self._playhead_color = QColor("#4a9eff")

        self.setMinimumHeight(24)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.setMouseTracking(True)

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
        self._playhead_value = max(
            self._minimum, min(self._maximum, self._playhead_value)
        )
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

    def _value_to_pos(self, value):
        track = self._track_rect()
        if self._maximum == self._minimum:
            return track.left()
        ratio = (value - self._minimum) / (self._maximum - self._minimum)
        return track.left() + ratio * track.width()

    def _pos_to_value(self, x):
        track = self._track_rect()
        if track.width() <= 0:
            return self._minimum
        ratio = (x - track.left()) / track.width()
        value = self._minimum + ratio * (self._maximum - self._minimum)
        return int(round(max(self._minimum, min(self._maximum, value))))

    def _track_rect(self):
        left = self._padding
        right = self.width() - self._padding
        center_y = self.height() / 2
        return QRectF(
            left, center_y - self._track_height / 2, right - left, self._track_height
        )

    def _hit_test(self, pos_x):
        start_x = self._value_to_pos(self._start_value)
        end_x = self._value_to_pos(self._end_value)
        play_x = self._value_to_pos(self._playhead_value)

        def dist(a, b):
            return abs(a - b)

        handle_threshold = self._handle_radius + 4
        play_threshold = self._handle_radius + 2

        if dist(pos_x, start_x) <= handle_threshold:
            return "start"
        if dist(pos_x, end_x) <= handle_threshold:
            return "end"
        if dist(pos_x, play_x) <= play_threshold:
            return "playhead"
        return None

    def mousePressEvent(self, a0):
        if a0.button() != Qt.MouseButton.LeftButton:
            return
        pos_x = a0.position().x()
        hit = self._hit_test(pos_x)
        if hit == "start":
            self._drag_mode = "start"
        elif hit == "end":
            self._drag_mode = "end"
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
        if not self._drag_mode:
            return
        pos_x = a0.position().x()
        value = self._pos_to_value(pos_x)
        if self._drag_mode == "start":
            if value > self._end_value:
                value = self._end_value
            self.setStartValue(value)
        elif self._drag_mode == "end":
            if value < self._start_value:
                value = self._start_value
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
        self._drag_mode = None

    def paintEvent(self, a0):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)

        track = self._track_rect()
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QBrush(self._track_color))
        painter.drawRoundedRect(track, 3, 3)

        start_x = self._value_to_pos(self._start_value)
        end_x = self._value_to_pos(self._end_value)
        range_rect = QRectF(start_x, track.top(), end_x - start_x, track.height())
        painter.setBrush(QBrush(self._range_color))
        painter.drawRoundedRect(range_rect, 3, 3)

        painter.setBrush(QBrush(self._handle_color))
        painter.setPen(QPen(QColor("#2a2a2a"), 1))
        painter.drawEllipse(
            QPointF(start_x, track.center().y()),
            self._handle_radius,
            self._handle_radius,
        )
        painter.drawEllipse(
            QPointF(end_x, track.center().y()),
            self._handle_radius,
            self._handle_radius,
        )

        play_x = self._value_to_pos(self._playhead_value)
        painter.setPen(QPen(self._playhead_color, self._playhead_width))
        painter.drawLine(
            int(play_x),
            int(track.top() - 6),
            int(play_x),
            int(track.bottom() + 6),
        )
