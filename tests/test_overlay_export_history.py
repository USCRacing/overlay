import os
import unittest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PyQt6.QtWidgets import QApplication

from widgets.gg_diagram import GGDiagram
from widgets.input_hud import InputHud
from widgets.text_overlay import TextOverlay


class OverlayExportHistoryTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls._app = QApplication.instance() or QApplication([])

    def test_gg_history_window_replaces_incremental_trail(self):
        widget = GGDiagram()
        widget.set_tail_seconds(3.0)
        widget.set_g_values(0.5, 0.5, 20.0)

        widget.set_history_window(
            10.0,
            [
                (6.9, 9.0, 9.0),
                (8.0, 0.1, 0.2),
                (10.0, 0.3, 0.4),
            ],
        )

        self.assertEqual(widget._trail, [(8.0, 0.1, 0.2), (10.0, 0.3, 0.4)])
        self.assertEqual(widget._lat_g, 0.3)
        self.assertEqual(widget._long_g, 0.4)

    def test_input_history_window_uses_direct_steering_without_smoothing(self):
        widget = InputHud()
        widget.set_inputs(0.0, 0.0, 0.0, 0.0)
        widget.set_inputs(0.0, 0.0, 1.0, 1.0)
        self.assertLess(widget._steering, 1.0)

        widget.set_history_window(
            1.0,
            [
                (0.0, 0.0, 0.0, 0.0),
                (1.0, 100.0, 50.0, 1.0),
            ],
        )

        self.assertEqual(widget._history[-1], (1.0, 1.0, 0.5, 1.0))
        self.assertEqual(widget._steering, 1.0)
        self.assertEqual(widget._smoothed_steering, 1.0)

    def test_text_history_window_can_skip_compact_resize(self):
        widget = TextOverlay()
        widget.set_show_graph(False)
        widget.set_value(1, 0.0)
        initial_size = widget.size()

        widget.set_history_window(
            1.0,
            "a much longer value than the compact box previously needed",
            [(0.0, 1.0), (1.0, 2.0)],
            resize=False,
        )

        self.assertEqual(widget.size(), initial_size)
        self.assertEqual(widget._history, [(0.0, 1.0), (1.0, 2.0)])

    def test_history_windows_are_idempotent_after_unrelated_preview_state(self):
        gg = GGDiagram()
        gg.set_tail_seconds(2.0)
        gg_window = [(3.0, 0.2, 0.3), (4.0, 0.4, 0.5)]
        gg.set_history_window(4.0, gg_window)
        gg_snapshot = (list(gg._trail), gg._lat_g, gg._long_g)
        gg.set_g_values(9.0, 9.0, 99.0)
        gg.set_history_window(4.0, gg_window)
        self.assertEqual((list(gg._trail), gg._lat_g, gg._long_g), gg_snapshot)

        inputs = InputHud()
        input_window = [(3.0, 10.0, 20.0, -0.5), (4.0, 90.0, 80.0, 0.75)]
        inputs.set_history_window(4.0, input_window)
        input_snapshot = (list(inputs._history), inputs._steering, inputs._smoothed_steering)
        inputs.set_inputs(0.0, 0.0, -1.0, 99.0)
        inputs.set_history_window(4.0, input_window)
        self.assertEqual(
            (list(inputs._history), inputs._steering, inputs._smoothed_steering),
            input_snapshot,
        )

        text = TextOverlay()
        text_window = [(3.0, 1.0), (4.0, 2.0)]
        text.set_history_window(4.0, "2.0", text_window, resize=False)
        text_snapshot = (list(text._history), text._value)
        text.set_value("unrelated", 99.0)
        text.set_history_window(4.0, "2.0", text_window, resize=False)
        self.assertEqual((list(text._history), text._value), text_snapshot)


if __name__ == "__main__":
    unittest.main()
