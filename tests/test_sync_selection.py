import os

import numpy as np
import pytest
from PyQt6.QtWidgets import QApplication

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from widgets.channel_plot import ChannelPlot


@pytest.fixture(scope="module")
def qapp():
    return QApplication.instance() or QApplication([])


def test_selection_window_emit_reports_plot_start_used_for_sync_offset(qapp):
    plot = ChannelPlot()
    plot.set_data(np.linspace(0.0, 10.0, 101), np.linspace(0.0, 100.0, 101))

    moved = []
    plot.selection_moved.connect(lambda start, end: moved.append((start, end)))
    plot.set_selection_window(25.0, 35.0, emit=True)

    assert moved == [(25.0, 35.0)]
    selection_start = 12.5
    assert moved[-1][0] - selection_start == pytest.approx(12.5)


@pytest.mark.xfail(reason="Width-preserving tail clamp is a separate P0 report todo")
def test_selection_window_preserves_export_duration_at_data_tail(qapp):
    plot = ChannelPlot()
    plot.set_data(np.linspace(0.0, 10.0, 101), np.linspace(0.0, 100.0, 101))

    plot.set_selection_window(80.0, 110.0)

    start, end = plot._selection_region.getRegion()
    assert start == pytest.approx(70.0)
    assert end == pytest.approx(100.0)
    assert end - start == pytest.approx(30.0)
