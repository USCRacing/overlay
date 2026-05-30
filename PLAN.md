# Telemetry Overlay Application - Development Plan

## Current Goals
- Keep video/telemetry sync simple: video range sets duration, plot window sets offset.
- Make overlay export reliable and visually consistent with preview.
- Keep export UX responsive and clear for long-running renders.
- Improve overlay customization for practical race-analysis layouts.

## Completed Work

### Sync and Selection
- Added dual-handle video range selection (`widgets/range_slider.py`) and wired it through `views/video_player.py` and `views/main_window.py`.
- Added fixed-length telemetry selection region on plots and synchronized movement across all channel plots (`widgets/channel_plot.py`, `widgets/multi_channel_plot.py`).
- Implemented sync offset workflow where moving plot selection updates telemetry/video alignment and visible sync label (`views/main_window.py`).
- Removed old/manual sync dialog path and consolidated on range-window sync behavior.
- Added plot drag playback behavior: pause while dragging, resume when done.
- Added keyboard nudging for telemetry selection window:
  - Arrow: 1 second
  - Shift+Arrow: 0.1 second
  - Hold key (~3s): 10 second stepping

### Export Pipeline
- Implemented offline FFmpeg export path in `controllers/export_renderer.py`.
- Export now updates overlays using export-safe path (`for_export=True`) to reduce animation/repaint issues.
- Added overlay placement scaling from preview-space bounds to export resolution for more accurate final positioning.
- Added overwrite confirmation before writing output.
- Added export progress and status updates in dialog (`views/export_dialog.py`).
- Added done-mode UI state in export dialog so completion can be acknowledged explicitly.

### Overlay and Settings Improvements
- Added bar overlay size controls (width/height) in settings (`views/settings_panel.py`).
- Extended overlay model with bar size override fields (`models/overlay_instance.py`).
- Updated bar widget to support explicit sizing (`widgets/bar_overlay.py`).
- Replaced the older RPM gauge with the combined gauge overlay (`widgets/gauge_overlay.py`).
- Refined visual styling for text/bar/gauge overlays (`widgets/text_overlay.py`, `widgets/bar_overlay.py`, `widgets/gauge_overlay.py`).
- Improved transparency/background behavior in GG and GPS overlays (`widgets/gg_diagram.py`, `widgets/gps_track.py`).

## Future Work

### Export Stability and UX
- Finalize one clean export execution model (single-threaded with event pumping vs dedicated worker thread) and remove any leftover mixed-path logic in `views/main_window.py`.
- Verify export dialog always remains responsive during long exports, including overwrite cases.
- Ensure done-state is consistently shown after successful export in all branches.
- Add a robust cancel path with deterministic cleanup messaging.

### Export Accuracy Validation
- Run end-to-end visual validation on multiple resolutions/aspect ratios to confirm overlay position and scale accuracy.
- Validate overlay parity between preview and exported video (RPM, text, bar, GG, GPS).
- Confirm sync offset correctness over long clips and non-zero starting offsets.

### Quality and Performance
- Add regression tests for selection/sync behavior and overlay settings serialization rules.
- Add timing/performance profiling for export frame loop and memory usage.
- Evaluate optional background worker/thread for export to keep UI fully non-blocking under heavy workloads.

### Documentation and Product Polish
- Add short in-app tooltip/help text for selection/sync keyboard controls.
- Document known limitations (codec support, FFmpeg dependency, no persistent session state yet).
