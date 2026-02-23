import os
import subprocess
import tempfile
import threading
from pathlib import Path

import cv2
import numpy as np
from PyQt6.QtCore import QObject, QSize, Qt, pyqtSignal
from PyQt6.QtGui import QImage, QPainter
from PyQt6.QtWidgets import QWidget


class VideoExporter(QObject):
    progress_changed = pyqtSignal(int)
    export_finished = pyqtSignal(str)
    export_failed = pyqtSignal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self._input_video_path = None
        self._output_path = None
        self._start_time = 0.0
        self._end_time = None
        self._fps = 30.0
        self._overlays = []
        self._cancel_flag = False
        self._export_thread = None

    @property
    def input_video_path(self):
        return self._input_video_path

    @input_video_path.setter
    def input_video_path(self, value):
        self._input_video_path = value

    @property
    def output_path(self):
        return self._output_path

    @output_path.setter
    def output_path(self, value):
        self._output_path = value

    @property
    def start_time(self):
        return self._start_time

    @start_time.setter
    def start_time(self, value):
        self._start_time = value

    @property
    def end_time(self):
        return self._end_time

    @end_time.setter
    def end_time(self, value):
        self._end_time = value

    @property
    def fps(self):
        return self._fps

    @fps.setter
    def fps(self, value):
        self._fps = value

    def set_overlays(self, overlay_list):
        self._overlays = list(overlay_list)

    def export(self, progress_callback=None):
        if progress_callback:
            self.progress_changed.connect(progress_callback)

        self._cancel_flag = False
        self._export_thread = threading.Thread(target=self._do_export)
        self._export_thread.start()

    def cancel(self):
        self._cancel_flag = True
        if self._export_thread and self._export_thread.is_alive():
            self._export_thread.join(timeout=5.0)

    def _do_export(self):
        try:
            cap = cv2.VideoCapture(self._input_video_path)
            if not cap.isOpened():
                self.export_failed.emit("Failed to open input video")
                return

            total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
            video_fps = cap.get(cv2.CAP_PROP_FPS)
            width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
            height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))

            start_frame = int(self._start_time * video_fps)
            end_frame = (
                total_frames
                if self._end_time is None
                else int(self._end_time * video_fps)
            )
            end_frame = min(end_frame, total_frames)

            cap.set(cv2.CAP_PROP_POS_FRAMES, start_frame)

            with tempfile.TemporaryDirectory() as temp_dir:
                frame_pattern = os.path.join(temp_dir, "frame_%06d.png")
                frame_count = 0
                current_frame = start_frame

                while current_frame < end_frame and not self._cancel_flag:
                    ret, frame = cap.read()
                    if not ret:
                        break

                    frame_with_overlay = self._render_overlay(frame, frame_count)
                    frame_path = os.path.join(temp_dir, f"frame_{frame_count:06d}.png")
                    cv2.imwrite(frame_path, frame_with_overlay)

                    frame_count += 1
                    current_frame += 1

                    progress = int(
                        (current_frame - start_frame) / (end_frame - start_frame) * 100
                    )
                    self.progress_changed.emit(progress)

                cap.release()

                if self._cancel_flag:
                    self.export_failed.emit("Export cancelled")
                    return

                self._encode_video(temp_dir, frame_count, width, height)

            self.export_finished.emit(self._output_path)

        except Exception as e:
            self.export_failed.emit(str(e))

    def _render_overlay(self, frame, frame_index):
        height, width = frame.shape[:2]
        qimage = QImage(
            frame.data, width, height, frame.strides[0], QImage.Format.Format_BGR888
        ).copy()

        painter = QPainter(qimage)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)

        for overlay in self._overlays:
            if hasattr(overlay, "render"):
                overlay.render(painter, qimage.size())

        painter.end()

        ptr = qimage.bits()
        ptr.setsize(qimage.sizeInBytes())
        arr = np.frombuffer(ptr, dtype=np.uint8).reshape((height, width, 4))
        return cv2.cvtColor(arr, cv2.COLOR_BGRA2BGR)

    def _encode_video(self, temp_dir, frame_count, width, height):
        input_pattern = os.path.join(temp_dir, "frame_%06d.png")

        cmd = [
            "ffmpeg",
            "-y",
            "-framerate",
            str(self._fps),
            "-i",
            input_pattern,
            "-c:v",
            "libx264",
            "-preset",
            "medium",
            "-crf",
            "23",
            "-pix_fmt",
            "yuv420p",
            "-movflags",
            "+faststart",
            self._output_path,
        ]

        result = subprocess.run(cmd, capture_output=True, text=True)
        if result.returncode != 0:
            raise RuntimeError(f"FFmpeg encoding failed: {result.stderr}")
