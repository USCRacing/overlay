from PyQt6.QtWidgets import QWidget
from PyQt6.QtCore import Qt
import pyqtgraph as pg
import numpy as np


class GGDiagram(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self._lat_g = 0.0
        self._long_g = 0.0
        self._trail = []
        self._max_trail = 100
        self._max_g = 2.0

        layout = pg.GraphicsLayoutWidget(self)
        layout.setBackground("#1a1a1a")

        self._plot = layout.addPlot()
        self._plot.setAspectLocked(ratio=1)
        self._plot.setXRange(-self._max_g, self._max_g)
        self._plot.setYRange(-self._max_g, self._max_g)
        self._plot.setMouseEnabled(x=False, y=False)
        self._plot.setMenuEnabled(False)
        self._plot.hideButtons()

        self._plot.getAxis("left").setLabel("Lat G", color="#ffffff")
        self._plot.getAxis("bottom").setLabel("Long G", color="#ffffff")
        self._plot.getAxis("left").setPen("#555555")
        self._plot.getAxis("bottom").setPen("#555555")
        self._plot.getAxis("left").setTextPen("#ffffff")
        self._plot.getAxis("bottom").setTextPen("#ffffff")

        for i in range(5):
            circle = pg.QtWidgets.QGraphicsEllipseItem()
            g_val = i * 0.5
            r = g_val / self._max_g * self._max_g
            circle.setRect(-g_val, -g_val, g_val * 2, g_val * 2)
            circle.setPen(pg.mkPen("#333333", width=1))
            self._plot.addItem(circle)

        circle_2g = pg.QtWidgets.QGraphicsEllipseItem()
        circle_2g.setRect(-self._max_g, -self._max_g, self._max_g * 2, self._max_g * 2)
        circle_2g.setPen(pg.mkPen("#ffffff", width=2))
        self._plot.addItem(circle_2g)

        for g_val in np.arange(-1.5, 2.0, 0.5):
            self._plot.plot(
                [g_val, g_val],
                [-self._max_g, self._max_g],
                pen=pg.mkPen("#333333", width=1),
            )
            self._plot.plot(
                [-self._max_g, self._max_g],
                [g_val, g_val],
                pen=pg.mkPen("#333333", width=1),
            )

        self._trail_scatter = pg.ScatterPlotItem(size=4, pen=None)
        self._plot.addItem(self._trail_scatter)

        self._current_scatter = pg.ScatterPlotItem(
            size=16, pen=None, brush=pg.mkBrush("#e74c3c")
        )
        self._plot.addItem(self._current_scatter)

        self.setLayout(pg.QtWidgets.QVBoxLayout())
        self.layout().addWidget(layout)
        self.layout().setContentsMargins(0, 0, 0, 0)
        self.setMinimumSize(200, 200)
        self.setStyleSheet("background-color: #1a1a1a;")

    def set_g_values(self, lat_g, long_g):
        self._lat_g = lat_g
        self._long_g = long_g

        self._trail.append((lat_g, long_g))
        if len(self._trail) > self._max_trail:
            self._trail.pop(0)

        self._update_display()

    def _update_display(self):
        if self._trail:
            trail_x = [p[1] for p in self._trail]
            trail_y = [p[0] for p in self._trail]

            brushes = []
            n = len(self._trail)
            for i in range(n):
                alpha = int(50 + 150 * (i / n))
                color = pg.mkColor(f"rgba(255, 255, 255, {alpha})")
                brushes.append(pg.mkBrush(color))

            self._trail_scatter.setData(x=trail_x, y=trail_y, brush=brushes)

        self._current_scatter.setData(x=[self._long_g], y=[self._lat_g])
