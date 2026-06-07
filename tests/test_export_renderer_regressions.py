import io
import inspect
import os

import pytest
from PyQt6.QtWidgets import QApplication

import controllers.export_renderer as export_renderer
from controllers.export_renderer import ExportError, _parse_fraction, render_export
import views.main_window as main_window_module
from views.export_dialog import ExportDialog
from views.main_window import MainWindow, _ExportUiBridge, _ExportWorker


def test_parse_fraction_handles_ratios_numbers_and_bad_values():
    assert _parse_fraction("30000/1001") == pytest.approx(29.97002997)
    assert _parse_fraction("60") == pytest.approx(60.0)
    assert _parse_fraction("1/0") == pytest.approx(0.0)
    assert _parse_fraction("not-a-rate") == pytest.approx(0.0)
    assert _parse_fraction("") == pytest.approx(0.0)


def test_render_export_rejects_selection_that_clamps_past_video_duration(monkeypatch):
    monkeypatch.setattr(
        export_renderer,
        "_probe_video",
        lambda _path: {
            "width": 640,
            "height": 360,
            "fps": 30.0,
            "duration": 10.0,
            "bit_rate": 0,
            "has_audio": False,
        },
    )

    with pytest.raises(ExportError, match="Selection duration"):
        render_export("input.mp4", "output.mp4", 12.0, 15.0, "source")


class _FakeStdout:
    def __init__(self, frame_size, frame_count):
        self._frame_size = frame_size
        self._remaining = frame_count

    def read(self, size):
        if self._remaining <= 0:
            return b""
        self._remaining -= 1
        return b"\x00" * min(size, self._frame_size)


class _FakeStdin:
    def __init__(self):
        self.writes = []
        self.closed = False

    def write(self, data):
        self.writes.append(data)

    def close(self):
        self.closed = True


class _FakeProcess:
    def __init__(self, stdout=None, stdin=None):
        self.stdout = stdout
        self.stdin = stdin
        self.stderr = io.BytesIO()
        self.returncode = 0
        self.killed = False

    def kill(self):
        self.killed = True
        self.returncode = -9

    def wait(self):
        return self.returncode


def test_render_export_reports_progress_for_fractional_frame_selection(monkeypatch):
    frame_size = 2 * 1 * 4
    encoder_stdin = _FakeStdin()

    monkeypatch.setattr(
        export_renderer,
        "_probe_video",
        lambda _path: {
            "width": 2,
            "height": 1,
            "fps": 10.0,
            "duration": 10.0,
            "bit_rate": 0,
            "has_audio": False,
        },
    )

    def fake_popen(_cmd, stdout=None, stderr=None, stdin=None):
        if stdout is not None:
            return _FakeProcess(stdout=_FakeStdout(frame_size, frame_count=10))
        return _FakeProcess(stdin=encoder_stdin)

    monkeypatch.setattr(export_renderer.subprocess, "Popen", fake_popen)

    progress = []
    render_export(
        "input.mp4",
        "output.mp4",
        1.0,
        1.26,
        "source",
        progress_callback=lambda frame, total: progress.append((frame, total)),
    )

    assert progress == [(1, 3), (2, 3), (3, 3)]
    assert len(encoder_stdin.writes) == 3
    assert encoder_stdin.closed


def test_export_worker_emits_status_progress_and_success(monkeypatch):
    def fake_render(
        _video_path,
        _output_path,
        _start_time,
        _end_time,
        _quality,
        compose_frame_callback=None,
        progress_callback=None,
        status_callback=None,
        should_cancel=None,
    ):
        assert should_cancel is not None
        assert not should_cancel()
        status_callback("Rendering export...")
        assert compose_frame_callback(b"frame", 1.0, 2, 3) == b"composed"
        progress_callback(1, 2)

    monkeypatch.setattr(main_window_module, "render_export", fake_render)

    worker = _ExportWorker("input.mp4", "output.mp4", 0.0, 1.0, "source")
    statuses = []
    progress = []
    succeeded = []

    def compose(request):
        request.result = b"composed"
        request.done.set()

    worker.status.connect(statuses.append)
    worker.progress.connect(progress.append)
    worker.succeeded.connect(succeeded.append)
    worker.compose_requested.connect(compose)

    worker.run()

    assert statuses == ["Rendering export..."]
    assert progress == [50]
    assert succeeded == ["output.mp4"]


def test_export_worker_emits_failure(monkeypatch):
    def fake_render(*_args, **_kwargs):
        raise main_window_module.ExportError("FFmpeg failed")

    monkeypatch.setattr(main_window_module, "render_export", fake_render)

    worker = _ExportWorker("input.mp4", "output.mp4", 0.0, 1.0, "source")
    failed = []
    worker.failed.connect(failed.append)

    worker.run()

    assert failed == ["FFmpeg failed"]


def test_export_worker_emits_cancelled(monkeypatch):
    def fake_render(*_args, should_cancel=None, **_kwargs):
        assert should_cancel()
        raise main_window_module.ExportCancelled("Export cancelled")

    monkeypatch.setattr(main_window_module, "render_export", fake_render)

    worker = _ExportWorker("input.mp4", "output.mp4", 0.0, 1.0, "source")
    cancelled = []
    worker.cancelled.connect(cancelled.append)

    worker.cancel()
    worker.run()

    assert cancelled == ["Export cancelled"]


def test_export_video_no_longer_uses_modal_success_message_box():
    assert "QMessageBox.information" not in inspect.getsource(MainWindow.export_video)


def test_export_ui_bridge_keeps_success_message_after_late_status():
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    app = QApplication.instance() or QApplication([])
    assert app is not None

    class FakeMainWindow:
        _export_cancelled = False
        _telemetry_data = None
        _sync_offset = 0.0

        def _delete_export_temp_file(self, _path):
            raise AssertionError("success should not delete output")

        def _update_overlays_at_time(self, *_args, **_kwargs):
            raise AssertionError("not used")

    dialog = ExportDialog()
    bridge = _ExportUiBridge(FakeMainWindow(), dialog, "output.mp4", [])
    try:
        bridge.export_succeeded("output.mp4")
        bridge.set_status("Export complete")

        assert dialog.status_label.text() == "Export successful. Saved to:\noutput.mp4"
    finally:
        bridge.deleteLater()
        dialog.close()
        dialog.deleteLater()
