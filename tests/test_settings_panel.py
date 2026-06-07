import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PyQt6.QtWidgets import QApplication

from views.settings_panel import SettingsPanel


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
