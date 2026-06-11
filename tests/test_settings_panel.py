import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PyQt6.QtWidgets import QApplication
from PyQt6.QtGui import QColor

from views.settings_panel import SettingsPanel


class _GeometryOverlay:
    enabled = True
    opacity = 1.0
    background_override = False
    background_color = QColor("#ebebeb")
    background_opacity = 0.35
    overlay_type = "logo"
    logo_path = ""
    logo_width = 180
    logo_height = 100

    def __init__(self):
        self.geometry = {"x": 50.0, "y": 70.0, "width": 180.0, "height": 100.0}
        self.canvas_size = (1920.0, 1080.0)
        self.intrinsic_size = (180.0, 100.0)

    def set_geometry(self, x, y, width, height):
        self.geometry = {"x": x, "y": y, "width": width, "height": height}


def test_text_graph_spin_controls_use_compact_widths():
    app = QApplication.instance() or QApplication([])
    assert app is not None
    panel = SettingsPanel()
    try:
        assert panel._text_graph_min_spin.minimumWidth() == 84
        assert panel._text_graph_min_spin.maximumWidth() == 84
        assert panel._text_graph_max_spin.minimumWidth() == 84
        assert panel._text_graph_max_spin.maximumWidth() == 84
        assert panel._text_graph_minor_interval_spin.minimumWidth() == 92
        assert panel._text_graph_minor_interval_spin.maximumWidth() == 92
    finally:
        panel.close()
        panel.deleteLater()


def test_geometry_controls_use_source_pixel_values():
    app = QApplication.instance() or QApplication([])
    assert app is not None
    panel = SettingsPanel()
    overlay = _GeometryOverlay()
    try:
        panel.set_overlay(overlay)

        assert panel._geometry_more_widget.isHidden()
        assert panel._x_spin.value() == 50
        assert panel._y_spin.value() == 70
        assert panel._width_spin.value() == 180
        assert panel._height_spin.value() == 100
        assert panel._scale_slider[1].value() == 100
        assert "X 50 px" in panel._geometry_summary_label.text()

        panel._geometry_more_button.click()
        assert not panel._geometry_more_widget.isHidden()

        panel._x_spin.setValue(120)
        panel._height_spin.setValue(140)

        assert overlay.geometry["x"] == 120
        assert overlay.geometry["y"] == 70
        assert overlay.geometry["width"] == 180
        assert overlay.geometry["height"] == 140
    finally:
        panel.close()
        panel.deleteLater()


def test_geometry_sliders_update_source_pixel_geometry():
    app = QApplication.instance() or QApplication([])
    assert app is not None
    panel = SettingsPanel()
    overlay = _GeometryOverlay()
    try:
        panel.set_overlay(overlay)

        panel._scale_slider[1].setValue(150)
        panel._x_slider[1].setValue(500)
        panel._y_slider[1].setValue(250)

        assert overlay.geometry["width"] == 270
        assert overlay.geometry["height"] == 150
        assert round(overlay.geometry["x"]) == 825
        assert round(overlay.geometry["y"]) == 232
        assert "270 x 150 px" in panel._geometry_summary_label.text()
    finally:
        panel.close()
        panel.deleteLater()
