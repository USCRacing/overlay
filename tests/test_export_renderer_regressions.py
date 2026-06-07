import io

import pytest

import controllers.export_renderer as export_renderer
from controllers.export_renderer import ExportError, _parse_fraction, render_export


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
