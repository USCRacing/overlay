from PyQt6.QtCore import QRectF, QSize, Qt
from PyQt6.QtGui import QColor, QFont, QPainter, QPen, QPixmap
from PyQt6.QtWidgets import QWidget

import utils.theme as T


class LogoOverlay(QWidget):
    DEFAULT_MAX_WIDTH = 180
    DEFAULT_MAX_HEIGHT = 100

    def __init__(self, parent=None):
        super().__init__(parent)
        self._logo_path = ""
        self._pixmap = QPixmap()
        self._scaled_pixmap = QPixmap()
        self._scaled_pixmap_size = QSize()
        self._background_color = QColor(235, 235, 235)
        self._background_opacity = 0.35
        self._logo_width = self.DEFAULT_MAX_WIDTH
        self._logo_height = self.DEFAULT_MAX_HEIGHT
        self._placeholder_font = T.font(10, QFont.Weight.DemiBold)

        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setFixedSize(self._logo_width, self._logo_height)

    def sizeHint(self):
        return QSize(self._logo_width, self._logo_height)

    def minimumSizeHint(self):
        return QSize(60, 40)

    def set_logo_path(self, path):
        self._logo_path = path or ""
        self._pixmap = QPixmap(self._logo_path) if self._logo_path else QPixmap()
        self._invalidate_scaled_pixmap()
        self.update()

    def default_logo_size(self):
        if self._pixmap.isNull():
            return QSize(self.DEFAULT_MAX_WIDTH, self.DEFAULT_MAX_HEIGHT)

        return self._pixmap.size().scaled(
            self.DEFAULT_MAX_WIDTH,
            self.DEFAULT_MAX_HEIGHT,
            Qt.AspectRatioMode.KeepAspectRatio,
        )

    def set_logo_size(self, width, height):
        self._logo_width = max(40, int(width))
        self._logo_height = max(30, int(height))
        self.setFixedSize(self._logo_width, self._logo_height)
        self._invalidate_scaled_pixmap()
        self.update()

    def set_background(self, color, opacity):
        self._background_color = QColor(color)
        self._background_opacity = max(0.0, min(1.0, float(opacity)))
        self.update()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._invalidate_scaled_pixmap()

    def _invalidate_scaled_pixmap(self):
        self._scaled_pixmap = QPixmap()
        self._scaled_pixmap_size = QSize()

    def _scaled_logo_pixmap(self, size):
        if self._pixmap.isNull() or size.isEmpty():
            return QPixmap()

        if self._scaled_pixmap.isNull() or self._scaled_pixmap_size != size:
            self._scaled_pixmap = self._pixmap.scaled(
                size,
                Qt.AspectRatioMode.KeepAspectRatio,
                Qt.TransformationMode.SmoothTransformation,
            )
            self._scaled_pixmap_size = QSize(size)

        return self._scaled_pixmap

    def paintEvent(self, a0):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        painter.setRenderHint(QPainter.RenderHint.TextAntialiasing)

        rect = QRectF(self.rect())

        if not self._pixmap.isNull():
            scaled = self._scaled_logo_pixmap(rect.size().toSize())
            x = rect.x() + (rect.width() - scaled.width()) / 2
            y = rect.y() + (rect.height() - scaled.height()) / 2
            painter.drawPixmap(int(x), int(y), scaled)
            return

        placeholder_rect = rect.adjusted(1, 1, -1, -1)
        bg = QColor(self._background_color)
        bg.setAlpha(int(255 * self._background_opacity))
        border_alpha = max(0, int(50 * self._background_opacity))
        painter.setBrush(bg)
        painter.setPen(QPen(QColor(255, 255, 255, border_alpha), 1))
        painter.drawRoundedRect(placeholder_rect, T.RADIUS_MD, T.RADIUS_MD)

        text_rect = placeholder_rect.adjusted(8, 8, -8, -8)
        painter.setPen(QPen(QColor(T.TEXT_SECONDARY)))
        painter.setFont(self._placeholder_font)
        painter.drawText(
            text_rect,
            Qt.AlignmentFlag.AlignCenter,
            "Select Logo",
        )
