from PyQt6.QtWidgets import QWidget
from PyQt6.QtCore import Qt, QPointF, pyqtSignal, QRectF
from PyQt6.QtGui import QPainter, QPen, QColor
import math


class OverlayWidget(QWidget):
    position_changed = pyqtSignal(float, float)
    scale_changed = pyqtSignal(float)
    selected = pyqtSignal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self._position = QPointF(0.5, 0.5)
        self._scale = 1.0
        self._opacity = 1.0
        self._enabled = True
        self._selected = False
        self._dragging = False
        self._drag_offset = QPointF()
        self.setMouseTracking(True)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)

    def position(self):
        return self._position

    def scale(self):
        return self._scale

    def opacity(self):
        return self._opacity

    def is_enabled(self):
        return self._enabled

    def set_position(self, x, y):
        x = max(0.0, min(1.0, x))
        y = max(0.0, min(1.0, y))
        if self._position.x() != x or self._position.y() != y:
            self._position = QPointF(x, y)
            self._update_geometry()
            self.position_changed.emit(x, y)

    def set_scale(self, scale):
        scale = max(0.5, min(2.0, scale))
        if not math.isclose(self._scale, scale):
            self._scale = scale
            self._update_geometry()
            self.scale_changed.emit(scale)

    def set_opacity(self, opacity):
        opacity = max(0.0, min(1.0, opacity))
        if not math.isclose(self._opacity, opacity):
            self._opacity = opacity
            self.setWindowOpacity(opacity)
            self.update()

    def set_enabled(self, enabled):
        if self._enabled != enabled:
            self._enabled = enabled
            self.setEnabled(enabled)
            self.update()

    def set_selected(self, selected):
        if self._selected != selected:
            self._selected = selected
            self.update()
            if selected:
                self.selected.emit()

    def to_dict(self):
        return {
            "position_x": self._position.x(),
            "position_y": self._position.y(),
            "scale": self._scale,
            "opacity": self._opacity,
            "enabled": self._enabled,
        }

    @classmethod
    def from_dict(cls, d, parent=None):
        widget = cls(parent)
        widget._position = QPointF(d.get("position_x", 0.5), d.get("position_y", 0.5))
        widget._scale = d.get("scale", 1.0)
        widget._opacity = d.get("opacity", 1.0)
        widget._enabled = d.get("enabled", True)
        widget._update_geometry()
        return widget

    def _update_geometry(self):
        parent = self.parentWidget()
        if parent:
            parent_rect = parent.rect()
            base_size = self.sizeHint()
            scaled_width = int(base_size.width() * self._scale)
            scaled_height = int(base_size.height() * self._scale)
            x = int(parent_rect.width() * self._position.x() - scaled_width / 2)
            y = int(parent_rect.height() * self._position.y() - scaled_height / 2)
            self.setGeometry(x, y, scaled_width, scaled_height)

    def sizeHint(self):
        return self.minimumSizeHint()

    def minimumSizeHint(self):
        return (
            self.minimumSize()
            if self.minimumSize().isValid()
            else super().minimumSizeHint()
        )

    def paintEvent(self, event):
        super().paintEvent(event)
        if self._selected:
            painter = QPainter(self)
            painter.setRenderHint(QPainter.RenderHint.Antialiasing)
            pen = QPen(QColor(255, 165, 0), 2, Qt.PenStyle.DashLine)
            painter.setPen(pen)
            rect = QRectF(self.rect()).adjusted(1, 1, -1, -1)
            painter.drawRect(rect)

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton and self._enabled:
            self._dragging = True
            self._drag_offset = event.position()
            self.set_selected(True)
            event.accept()
        else:
            super().mousePressEvent(event)

    def mouseMoveEvent(self, event):
        if self._dragging and self._enabled:
            parent = self.parentWidget()
            if parent:
                global_pos = self.mapToParent(event.position().toPoint())
                new_x = (
                    global_pos.x() + self._drag_offset.x() - self.width() / 2
                ) / parent.width() + 0.5
                new_y = (
                    global_pos.y() + self._drag_offset.y() - self.height() / 2
                ) / parent.height() + 0.5
                self.set_position(new_x, new_y)
            event.accept()
        else:
            super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self._dragging = False
            event.accept()
        else:
            super().mouseReleaseEvent(event)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._update_geometry()
