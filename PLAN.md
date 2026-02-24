# Telemetry Overlay Application - Development Plan (Updated)

## Goals
- Fast video preview with instant load
- Reliable channel selection + plotting
- Overlay widgets bound to telemetry channels
- Usable playback controls with icons
- Segment selection + telemetry sync
- Export pipeline that re-renders overlays only on export

---

## Phase 0: Stabilize Core Data + UI Wiring
1) Replace fixed channel list with real channel list from parsed .ld
- Build dynamic channel list UI from `TelemetryData.get_channel_names()`
- Keep optional "suggested" presets for common channels (RPM/Speed/Throttle/Brake/LatG/LonG)
- Use `Channel.get_time_array()` directly for plotting

2) Fix channel-map usage for overlays
- Keep pattern mapping for overlay auto-binding
- Store channel bindings per overlay and allow overriding in SettingsPanel

Files: `views/main_window.py`, `widgets/multi_channel_plot.py`, `views/settings_panel.py`

---

## Phase 1: Overlay System Integration
1) Make overlays derive from `OverlayWidget`
- Enable drag, select, and settings binding
- Wire overlay selection to `SettingsPanel.set_overlay`
- Implement per-overlay channel binding (e.g., RPM gauge reads assigned channel)

2) Add render support for export
- Add `render(painter, size)` to each overlay widget
- Ensure styling matches on-screen overlay

Files: `widgets/overlay_widget.py`, `widgets/rpm_gauge.py`, `widgets/gg_diagram.py`,
`widgets/pedal_bar.py`, `widgets/gps_track.py`, `views/main_window.py`

---

## Phase 2: Video Playback UX
1) Improve controls
- Use standard Qt icons or bundled SVGs for play/pause/stop/skip
- Add disabled states until video is loaded
- Keep text fallback for missing icons

2) Fast preview vs export
- Preview: keep `QMediaPlayer` for instant playback
- Export: `VideoExporter` + ffmpeg only when user clicks Export
- Implement `VideoPlayer.get_frame_at_time` if needed for frame-accurate export

Files: `views/video_player.py`, `utils/video_exporter.py`

---

## Phase 3: Sync + Segment Selection
1) Range selection tools
- Add in/out markers on timeline
- Allow drag handles to select a segment
- Display start/end times and duration

2) Sync workflows
- "Sync at current frame" + "Sync from segment"
- Store and display telemetry/video offset

Files: `views/main_window.py`, `widgets/channel_plot.py`

---

## Phase 4: Channel Auto-Detect + Presets
1) Auto-bind overlays using channel patterns
- Use pattern matching to preselect best channels from .ld
- Provide fallback to manual selection

2) Provide default overlay presets
- RPM -> RPM
- G-G -> Lat/Long G
- Pedal -> Throttle/Brake
- GPS -> GPS Lat/Lon

Files: `views/main_window.py`, `models/telemetry_data.py`

---

## Phase 5: Export Flow
1) Export dialog + progress
- Choose segment, output path, fps/quality
- Live progress + cancel

2) Render overlay + encode
- Render each frame with overlays
- Encode via ffmpeg

Files: `utils/video_exporter.py`, `views/main_window.py`

---

## Phase 6: QA + Performance
- Verify plots update with playback
- Validate sync accuracy
- Measure export time and memory usage
- Ensure large LD files don’t lock UI (use worker thread)
