import json
import math
import subprocess
from PyQt6.QtGui import QImage, QPainter

from utils.perf import timed


class ExportError(RuntimeError):
    pass


class ExportCancelled(ExportError):
    pass


def _parse_fraction(value):
    if not value:
        return 0.0
    if "/" in value:
        num, den = value.split("/", 1)
        try:
            num_val = float(num)
            den_val = float(den)
            if den_val == 0:
                return 0.0
            return num_val / den_val
        except ValueError:
            return 0.0
    try:
        return float(value)
    except ValueError:
        return 0.0


def _probe_video(video_path):
    cmd = [
        "ffprobe",
        "-v",
        "error",
        "-show_streams",
        "-show_format",
        "-of",
        "json",
        video_path,
    ]
    try:
        output = subprocess.check_output(cmd, stderr=subprocess.STDOUT)
    except FileNotFoundError as exc:
        raise ExportError("ffprobe not found. Install FFmpeg.") from exc
    except subprocess.CalledProcessError as exc:
        raise ExportError(exc.output.decode("utf-8", errors="ignore")) from exc

    data = json.loads(output.decode("utf-8"))
    streams = data.get("streams", [])
    fmt = data.get("format", {})

    video_stream = None
    audio_stream = None
    for stream in streams:
        if stream.get("codec_type") == "video" and video_stream is None:
            video_stream = stream
        if stream.get("codec_type") == "audio" and audio_stream is None:
            audio_stream = stream

    if video_stream is None:
        raise ExportError("No video stream found.")

    width = int(video_stream.get("width") or 0)
    height = int(video_stream.get("height") or 0)
    fps = _parse_fraction(video_stream.get("avg_frame_rate") or video_stream.get("r_frame_rate"))
    if fps <= 0:
        fps = 30.0

    duration = float(fmt.get("duration") or 0.0)
    bit_rate = int(video_stream.get("bit_rate") or fmt.get("bit_rate") or 0)

    return {
        "width": width,
        "height": height,
        "fps": fps,
        "duration": duration,
        "bit_rate": bit_rate,
        "has_audio": audio_stream is not None,
    }


def _quality_video_settings(quality, source_width, source_height):
    if quality != "1080p":
        return source_width, source_height, None

    target_width = 1920
    target_height = 1080
    scale_filter = (
        f"scale={target_width}:{target_height}:force_original_aspect_ratio=decrease,"
        f"pad={target_width}:{target_height}:(ow-iw)/2:(oh-ih)/2"
    )
    return target_width, target_height, scale_filter


def _calculate_total_frames(duration, fps):
    if duration <= 0 or fps <= 0:
        return 0
    return max(1, int(math.ceil((duration * fps) - 1e-9)))


def _emit_progress(progress_callback, emitted_frames, total_frames):
    if not progress_callback or emitted_frames <= 0:
        return
    progress_total = max(1, total_frames)
    if emitted_frames >= progress_total:
        progress_callback(emitted_frames, emitted_frames)
    else:
        progress_callback(emitted_frames, progress_total)


def build_overlay_snapshot(overlays, video_player):
    items = []
    bounds = video_player.get_video_scene_rect()
    preview_width = max(1.0, bounds.width())
    preview_height = max(1.0, bounds.height())
    for overlay in overlays.values():
        if not overlay.enabled or not overlay.widget.isVisible():
            continue
        proxy = video_player.get_overlay_proxy(overlay.key)
        if proxy is None:
            continue
        widget = overlay.widget
        size = widget.size() if widget.size().isValid() else widget.sizeHint()
        widget_width = max(1.0, size.width())
        widget_height = max(1.0, size.height())
        scale = max(0.01, proxy.scale())
        preview_widget_width = widget_width * scale
        preview_widget_height = widget_height * scale
        available_w = max(1.0, preview_width - preview_widget_width)
        available_h = max(1.0, preview_height - preview_widget_height)
        pos = proxy.pos()

        x = (pos.x() - bounds.left()) / available_w
        y = (pos.y() - bounds.top()) / available_h
        items.append(
            {
                "overlay": overlay,
                "widget": widget,
                "pos_norm": (max(0.0, min(1.0, x)), max(0.0, min(1.0, y))),
                "scale": scale,
                "opacity": proxy.opacity(),
                "preview_size": (preview_width, preview_height),
                "widget_size": (widget_width, widget_height),
            }
        )
    return items


def compose_overlay_frame(
    frame_bytes,
    frame_time,
    target_width,
    target_height,
    overlay_items,
    telemetry_data,
    sync_offset,
    update_overlays,
):
    telemetry_time = frame_time + sync_offset
    if telemetry_data is not None:
        update_overlays(telemetry_time, for_export=True, frame_time=frame_time)

    image = QImage(
        frame_bytes,
        target_width,
        target_height,
        target_width * 4,
        QImage.Format.Format_RGBA8888,
    ).copy()

    painter = QPainter(image)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    for item in overlay_items:
        widget = item["widget"]
        opacity = item["opacity"]
        mapped_x, mapped_y, _mapped_width, _mapped_height, render_scale_x, render_scale_y = (
            mapped_overlay_rect(item, target_width, target_height)
        )

        painter.save()
        painter.setOpacity(opacity)
        painter.translate(mapped_x, mapped_y)
        painter.scale(render_scale_x, render_scale_y)
        widget.render(painter)
        painter.restore()
    painter.end()

    return image.bits().asstring(image.sizeInBytes())


def mapped_overlay_rect(item, target_width, target_height):
    norm_x, norm_y = item["pos_norm"]
    scale = item["scale"]
    preview_width, preview_height = item["preview_size"]
    widget_width, widget_height = item["widget_size"]
    render_scale_x = max(0.01, scale * target_width / max(1.0, preview_width))
    render_scale_y = max(0.01, scale * target_height / max(1.0, preview_height))
    mapped_width = widget_width * render_scale_x
    mapped_height = widget_height * render_scale_y
    mapped_x = norm_x * max(0.0, target_width - mapped_width)
    mapped_y = norm_y * max(0.0, target_height - mapped_height)
    return (
        mapped_x,
        mapped_y,
        mapped_width,
        mapped_height,
        render_scale_x,
        render_scale_y,
    )


def render_export(
    video_path,
    output_path,
    start_time,
    end_time,
    quality,
    compose_frame_callback=None,
    progress_callback=None,
    status_callback=None,
    should_cancel=None,
):
    if end_time <= start_time:
        raise ExportError("Selection duration must be greater than 0.")

    quality = quality or "source"

    info = _probe_video(video_path)
    duration = info["duration"]
    if duration <= 0:
        raise ExportError("Could not determine video duration.")

    start_time = max(0.0, min(duration, start_time))
    end_time = max(0.0, min(duration, end_time))
    if end_time <= start_time:
        raise ExportError("Selection duration must be greater than 0.")

    target_width = info["width"]
    target_height = info["height"]
    fps = info["fps"]
    bit_rate = info["bit_rate"]
    if target_width <= 0 or target_height <= 0:
        raise ExportError("Invalid video dimensions.")

    target_width, target_height, scale_filter = _quality_video_settings(
        quality,
        target_width,
        target_height,
    )

    if status_callback:
        status_callback("Preparing export...")

    duration_sel = end_time - start_time
    total_frames = _calculate_total_frames(duration_sel, fps)

    decoder_cmd = [
        "ffmpeg",
        "-v",
        "error",
        "-ss",
        f"{start_time:.3f}",
        "-t",
        f"{duration_sel:.3f}",
        "-i",
        video_path,
    ]
    if scale_filter:
        decoder_cmd += ["-vf", scale_filter]
    decoder_cmd += ["-f", "rawvideo", "-pix_fmt", "rgba", "-"]

    encoder_cmd = [
        "ffmpeg",
        "-y",
        "-v",
        "error",
        "-f",
        "rawvideo",
        "-pix_fmt",
        "rgba",
        "-s",
        f"{target_width}x{target_height}",
        "-r",
        f"{fps:.03f}",
        "-i",
        "-",
        "-ss",
        f"{start_time:.3f}",
        "-t",
        f"{duration_sel:.3f}",
        "-i",
        video_path,
        "-map",
        "0:v:0",
        "-map",
        "1:a?",
        "-c:v",
        "libx264",
        "-pix_fmt",
        "yuv420p",
        "-preset",
        "fast",
        "-threads",
        "0",
    ]

    if quality == "1080p":
        encoder_cmd += ["-crf", "20"]
    else:
        encoder_cmd += ["-crf", "18"]
        if bit_rate > 0:
            encoder_cmd += ["-b:v", str(bit_rate)]

    encoder_cmd += [
        "-c:a",
        "aac",
        "-movflags",
        "+faststart",
        "-shortest",
        output_path,
    ]

    try:
        decoder = subprocess.Popen(
            decoder_cmd,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
        )
    except FileNotFoundError as exc:
        raise ExportError("ffmpeg not found. Install FFmpeg.") from exc

    try:
        encoder = subprocess.Popen(
            encoder_cmd,
            stdin=subprocess.PIPE,
            stderr=subprocess.PIPE,
        )
    except FileNotFoundError as exc:
        decoder.kill()
        raise ExportError("ffmpeg not found. Install FFmpeg.") from exc

    frame_size = int(target_width * target_height * 4)
    cancelled = False
    emitted_frames = 0

    try:
        if status_callback:
            status_callback("Rendering export...")

        for frame_idx in range(total_frames):
            if decoder.stdout is None or encoder.stdin is None:
                break
            if should_cancel and should_cancel():
                cancelled = True
                break
            frame_bytes = decoder.stdout.read(frame_size)
            if not frame_bytes or len(frame_bytes) < frame_size:
                break

            frame_time = start_time + (frame_idx / fps)
            if compose_frame_callback:
                with timed("export.compose_frame", frame=frame_idx):
                    frame_bytes = compose_frame_callback(
                        frame_bytes,
                        frame_time,
                        target_width,
                        target_height,
                    )
            if should_cancel and should_cancel():
                cancelled = True
                break

            try:
                encoder.stdin.write(frame_bytes)
            except BrokenPipeError:
                break

            emitted_frames += 1
            _emit_progress(progress_callback, emitted_frames, total_frames)
    except Exception:
        decoder.kill()
        encoder.kill()
        decoder.wait()
        encoder.wait()
        raise
    finally:
        if encoder.stdin:
            try:
                encoder.stdin.close()
            except (BrokenPipeError, OSError):
                pass

    if cancelled:
        decoder.kill()
        encoder.kill()
        decoder.wait()
        encoder.wait()
        raise ExportCancelled("Export cancelled")

    decoder.wait()
    encoder.wait()

    if decoder.returncode != 0:
        error_output = ""
        if decoder.stderr is not None:
            error_output = decoder.stderr.read().decode("utf-8", errors="ignore")
        raise ExportError(error_output or "FFmpeg decode failed.")
    if encoder.returncode != 0:
        error_output = ""
        if encoder.stderr is not None:
            error_output = encoder.stderr.read().decode("utf-8", errors="ignore")
        raise ExportError(error_output or "FFmpeg encode failed.")

    if emitted_frames > 0 and emitted_frames < total_frames:
        _emit_progress(progress_callback, emitted_frames, emitted_frames)

    if status_callback:
        status_callback("Export complete")
