import os
import unittest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PyQt6.QtCore import QRectF
from PyQt6.QtGui import QColor, QImage, QPainter
from PyQt6.QtWidgets import QApplication

from widgets._paint_utils import draw_overlay_card


class PaintUtilsTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls._app = QApplication.instance() or QApplication([])

    def test_draw_overlay_card_paints_background_and_border(self):
        image = QImage(24, 24, QImage.Format.Format_ARGB32_Premultiplied)
        image.fill(QColor(0, 0, 0, 0))

        painter = QPainter(image)
        draw_overlay_card(
            painter,
            QRectF(2, 2, 20, 20),
            QColor("#336699"),
            1.0,
            radius=2,
            border_alpha=120,
        )
        painter.end()

        center = QColor(image.pixelColor(12, 12))
        edge = QColor(image.pixelColor(2, 12))

        self.assertGreater(center.alpha(), 0)
        self.assertEqual(center.name(), "#336699")
        self.assertGreater(edge.alpha(), 0)


if __name__ == "__main__":
    unittest.main()
