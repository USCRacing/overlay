from PyQt6.QtCore import QRectF, QSize, Qt
from PyQt6.QtGui import QColor, QFont, QPainter, QPen, QPixmap
from PyQt6.QtWidgets import QWidget

import utils.theme as T


class LogoOverlay(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self._logo_path = ""
        self._pixmap = QPixmap()
        self._background_color = QColor(235, 235, 235)
        self._background_opacity = 0.35
        self._logo_width = 180
        self._logo_height = 100

        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setFixedSize(self._logo_width, self._logo_height)

    def sizeHint(self):
        return QSize(self._logo_width, self._logo_height)

    def minimumSizeHint(self):
        return QSize(60, 40)

    def set_logo_path(self, path):
        self._logo_path = path or ""
        self._pixmap = QPixmap(self._logo_path) if self._logo_path else QPixmap()
        self.update()

    def set_logo_size(self, width, height):
        self._logo_width = max(40, int(width))
        self._logo_height = max(30, int(height))
        self.setFixedSize(self._logo_width, self._logo_height)
        self.update()

    def set_background(self, color, opacity):
        self._background_color = QColor(color)
        self._background_opacity = max(0.0, min(1.0, float(opacity)))
        self.update()

    def paintEvent(self, a0):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        painter.setRenderHint(QPainter.RenderHint.TextAntialiasing)

        rect = QRectF(self.rect()).adjusted(1, 1, -1, -1)
        bg = QColor(self._background_color)
        bg.setAlpha(int(255 * self._background_opacity))
        border_alpha = max(0, int(50 * self._background_opacity))
        painter.setBrush(bg)
        painter.setPen(QPen(QColor(255, 255, 255, border_alpha), 1))
        painter.drawRoundedRect(rect, T.RADIUS_MD, T.RADIUS_MD)

        logo_rect = rect.adjusted(8, 8, -8, -8)
        if not self._pixmap.isNull():
            scaled = self._pixmap.scaled(
                logo_rect.size().toSize(),
                Qt.AspectRatioMode.KeepAspectRatio,
                Qt.TransformationMode.SmoothTransformation,
            )
            x = logo_rect.x() + (logo_rect.width() - scaled.width()) / 2
            y = logo_rect.y() + (logo_rect.height() - scaled.height()) / 2
            painter.drawPixmap(int(x), int(y), scaled)
            return

        painter.setPen(QPen(QColor(T.TEXT_SECONDARY)))
        font = QFont(["Inter", "SF Pro Display", "Helvetica Neue", "Arial"])
        font.setPointSize(10)
        font.setWeight(QFont.Weight.DemiBold)
        painter.setFont(font)
        painter.drawText(
            logo_rect,
            Qt.AlignmentFlag.AlignCenter,
            "Select Logo",
        )
