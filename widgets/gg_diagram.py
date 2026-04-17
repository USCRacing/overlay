import math
import numpy as np
import pyqtgraph as pg
from PyQt6.QtWidgets import QWidget, QVBoxLayout
from PyQt6.QtGui import QColor
from PyQt6.QtCore import Qt

import utils.theme as T


class GGDiagram(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self._lat_g = 0.0
        self._long_g = 0.0
        self._trail = []
        self._max_trail = 120
        self._max_g = 2.0
        self._background_color = QColor(235, 235, 235)
        self._background_opacity = 0.35
        self._show_axes = True
        self._x_title = "Long G"
        self._y_title = "Lat G"
        self._grid_items = []

        self._setup_ui()
        self.setFixedSize(160, 160)

    def _setup_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)

        self._graphics_widget = pg.GraphicsLayoutWidget()
        self._graphics_widget.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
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

        # Trail: connected polyline with alpha fade for context
        self._trail_line = self._plot.plot(
            [], [], pen=pg.mkPen(color=QColor(255, 255, 255, 80), width=1)
        )

        # Current point — accent color, prominent
        self._current_scatter = pg.ScatterPlotItem(
            size=10,
            pen=pg.mkPen(color=T.ACCENT, width=1),
            brush=pg.mkBrush(T.ACCENT),
        )
        self._plot.addItem(self._current_scatter)

    # ---------------------------------------------------------------- Background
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

    # ---------------------------------------------------------------- Axes
    def _configure_axes(self):
        left_axis   = self._plot.getAxis("left")
        bottom_axis = self._plot.getAxis("bottom")
        right_axis  = self._plot.getAxis("right")
        top_axis    = self._plot.getAxis("top")

        right_axis.hide()
        top_axis.hide()

        if self._show_axes:
            left_axis.show()
            bottom_axis.show()
            for ax in (left_axis, bottom_axis):
                ax.setPen(pg.mkPen(color=T.BORDER_SUBTLE, width=1))
                ax.setTextPen(pg.mkPen(color=T.PLOT_AXIS_TEXT))
                ax.setTickFont(T.font_label())
            left_axis.setLabel(self._y_title, color=T.PLOT_AXIS_TEXT, size="9pt")
            bottom_axis.setLabel(self._x_title, color=T.PLOT_AXIS_TEXT, size="9pt")
        else:
            left_axis.hide()
            bottom_axis.hide()

    # ---------------------------------------------------------------- Grid
    def _build_grid(self):
        for item in self._grid_items:
            self._plot.removeItem(item)
        self._grid_items = []

        step = max(0.5, self._max_g / 4)

        # Friction circle rings — progressively lighter toward outer ring
        n_rings = int(self._max_g / step)
        for i in range(1, n_rings + 1):
            g_val = i * step
            alpha = 80 if i == n_rings else 45
            circle = pg.QtWidgets.QGraphicsEllipseItem(
                -g_val, -g_val, g_val * 2, g_val * 2
            )
            circle.setPen(pg.mkPen(QColor(255, 255, 255, alpha), width=1))
            self._plot.addItem(circle)
            self._grid_items.append(circle)

        # Crosshair lines (center axes)
        for pts in (([0, 0], [-self._max_g, self._max_g]),
                    ([-self._max_g, self._max_g], [0, 0])):
            line = self._plot.plot(
                pts[0], pts[1],
                pen=pg.mkPen(QColor(255, 255, 255, 35), width=1)
            )
            self._grid_items.append(line)

    # ---------------------------------------------------------------- Public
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
            xs = [p[1] for p in self._trail]
            ys = [p[0] for p in self._trail]
            self._trail_line.setData(x=xs, y=ys)

        self._current_scatter.setData(x=[self._long_g], y=[self._lat_g])
