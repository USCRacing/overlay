from PyQt6.QtCore import Qt
from PyQt6.QtGui import QColor, QLinearGradient, QPen

import utils.theme as T


def _color_with_alpha(color, alpha):
    result = QColor(color)
    result.setAlpha(max(0, min(255, int(alpha))))
    return result


def _make_gradient(rect, stops, orientation):
    if orientation == "vertical":
        gradient = QLinearGradient(rect.topLeft(), rect.bottomLeft())
    else:
        gradient = QLinearGradient(rect.topLeft(), rect.bottomRight())

    for position, color in stops:
        gradient.setColorAt(position, QColor(color))
    return gradient


def draw_overlay_card(
    painter,
    rect,
    background_color,
    opacity,
    *,
    radius=T.RADIUS_MD,
    base_gradient=None,
    gradient_orientation="diagonal",
    draw_background=True,
    border_alpha=None,
    border_alpha_scale=50,
    border_min_alpha=0,
    border_color=QColor(255, 255, 255),
    border_inset=0.0,
    shadow_color=None,
    shadow_offset_y=0,
):
    opacity = max(0.0, min(1.0, float(opacity)))

    if shadow_color is not None and shadow_offset_y:
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(shadow_color))
        painter.drawRoundedRect(
            rect.adjusted(0, shadow_offset_y, 0, shadow_offset_y),
            radius,
            radius,
        )

    painter.setPen(Qt.PenStyle.NoPen)
    if base_gradient is not None:
        painter.setBrush(_make_gradient(rect, base_gradient, gradient_orientation))
        painter.drawRoundedRect(rect, radius, radius)

    if draw_background:
        bg = _color_with_alpha(background_color, 255 * opacity)
        painter.setBrush(bg)
        painter.drawRoundedRect(rect, radius, radius)

    if border_alpha is None:
        border_alpha = max(border_min_alpha, int(border_alpha_scale * opacity))
    painter.setBrush(Qt.BrushStyle.NoBrush)
    painter.setPen(QPen(_color_with_alpha(border_color, border_alpha), 1))
    border_rect = rect.adjusted(border_inset, border_inset, -border_inset, -border_inset)
    painter.drawRoundedRect(border_rect, radius, radius)
