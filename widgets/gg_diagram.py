from PyQt6.QtWidgets import QWidget, QVBoxLayout
from PyQt6.QtGui import QColor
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
        self._background_color = QColor(235, 235, 235)
        self._background_opacity = 0.35
        self._show_axes = True
        self._x_title = "Long G"
        self._y_title = "Lat G"
        self._grid_items = []

        self._setup_ui()
        self.setFixedSize(150, 150)

    def _setup_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)

        self._graphics_widget = pg.GraphicsLayoutWidget()
        self._graphics_widget.setAttribute(
            Qt.WidgetAttribute.WA_TranslucentBackground, True
        )
        self._apply_background()
        layout.addWidget(self._graphics_widget)

        self._plot = self._graphics_widget.addPlot()
        self._plot.setAspectLocked(ratio=1)
        self._plot.setXRange(-self._max_g, self._max_g)
        self._plot.setYRange(-self._max_g, self._max_g)
        self._plot.setMouseEnabled(x=False, y=False)
        self._plot.setMenuEnabled(False)
        self._plot.hideButtons()

        self._configure_axes()
        self._build_grid()

        self._trail_scatter = pg.ScatterPlotItem(size=4, pen=None)
        self._plot.addItem(self._trail_scatter)

        self._current_scatter = pg.ScatterPlotItem(
            size=16, pen=None, brush=pg.mkBrush("#e74c3c")
        )
        self._plot.addItem(self._current_scatter)

    def _background_qcolor(self):
        if self._background_opacity <= 0.01:
            return None
        color = QColor(self._background_color)
        color.setAlpha(int(255 * self._background_opacity))
        return color

    def _apply_background(self):
        bg = self._background_qcolor()
        if bg is None:
            self._graphics_widget.setBackground(None)
            self._graphics_widget.setStyleSheet("background: transparent;")
        else:
            self._graphics_widget.setBackground(bg)
            self._graphics_widget.setStyleSheet("")

    def _configure_axes(self):
        left_axis = self._plot.getAxis("left")
        bottom_axis = self._plot.getAxis("bottom")

        if self._show_axes:
            left_axis.show()
            bottom_axis.show()
            left_axis.setLabel(self._y_title, color="#ffffff")
            bottom_axis.setLabel(self._x_title, color="#ffffff")
            left_axis.setPen("#555555")
            bottom_axis.setPen("#555555")
            left_axis.setTextPen("#ffffff")
            bottom_axis.setTextPen("#ffffff")
        else:
            left_axis.hide()
            bottom_axis.hide()

    def _build_grid(self):
        for item in self._grid_items:
            self._plot.removeItem(item)
        self._grid_items = []

        step = max(0.5, self._max_g / 4)
        for i in range(1, int(self._max_g / step) + 1):
            g_val = i * step
            circle = pg.QtWidgets.QGraphicsEllipseItem(
                -g_val, -g_val, g_val * 2, g_val * 2
            )
            circle.setPen(pg.mkPen("#333333", width=1))
            self._plot.addItem(circle)
            self._grid_items.append(circle)

        grid_vals = np.arange(-self._max_g, self._max_g + step, step)
        for g_val in grid_vals:
            line_x = self._plot.plot(
                [g_val, g_val],
                [-self._max_g, self._max_g],
                pen=pg.mkPen("#333333", width=1),
            )
            line_y = self._plot.plot(
                [-self._max_g, self._max_g],
                [g_val, g_val],
                pen=pg.mkPen("#333333", width=1),
            )
            self._grid_items.extend([line_x, line_y])

    def set_background(self, color, opacity):
        self._background_color = color
        self._background_opacity = max(0.0, min(1.0, opacity))
        self._apply_background()

    def set_max_g(self, value):
        self._max_g = max(0.5, float(value))
        self._plot.setXRange(-self._max_g, self._max_g)
        self._plot.setYRange(-self._max_g, self._max_g)
        self._build_grid()

    def set_axis_visibility(self, show_axes):
        self._show_axes = bool(show_axes)
        self._configure_axes()

    def set_axis_titles(self, x_title, y_title):
        self._x_title = x_title
        self._y_title = y_title
        self._configure_axes()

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
                brushes.append(pg.mkBrush(QColor(255, 255, 255, alpha)))

            self._trail_scatter.setData(x=trail_x, y=trail_y, brush=brushes)

        self._current_scatter.setData(x=[self._long_g], y=[self._lat_g])
