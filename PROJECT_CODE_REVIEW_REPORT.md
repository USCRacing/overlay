# Telemetry Overlay Application — Comprehensive Code Review

**Date:** 2026-06-06
**Scope:** Full codebase (~11,700 LOC across 36 Python files) — parsing, models, derived channels, video/sync, plots, overlay widgets, settings, export pipeline, persistence, tests.
**Method:** Full read of core correctness files (models, parsers, derived channels, export renderer, config, theme) plus deep subsystem reviews of the large UI files (`main_window.py` 2763 LOC, `settings_panel.py` 1347 LOC, video/timeline/plot widgets, and all overlay widgets). Validation commands run (see §13).

---

## 1. Executive Summary

**Overall health:** The application is **functional and well-structured for its size**. Module boundaries are sensible (parsers / models / widgets / views / controllers / utils), the theme system is genuinely centralized, the derived-channel formula evaluator is properly sandboxed (AST allow-list, no `__builtins__`), and there is a real test suite for the riskiest pure logic (formula eval, config serialization). `py_compile` and `ruff` pass cleanly; all 11 unit tests pass.

**Biggest risks (in priority order):**

1. **Export is non-deterministic and does not match preview.** Only the gauge has an export-safe update path. The history-driven overlays (GG trail, Input HUD steering smoothing, Text history graph) accumulate state from whatever timestamps were previously fed during preview, so exported graphs "grow in from empty" over the first few seconds and differ run-to-run. This undermines the product's core promise ("preview accurately represents export"). **(Critical)**
2. **Export runs synchronously on the GUI thread.** The frame loop blocks the UI; responsiveness depends entirely on `QApplication.processEvents()` inside progress callbacks, and the dialog can be dismissed (Esc / window close) while the render keeps running against a half-destroyed dialog. Cancel state is inferred from a button's enabled state rather than an explicit flag. **(Critical)**
3. **Sync offset — the single most important output of the sync workflow — is silently quantized/altered by the plot's width-clamping logic.** The offset is derived from a region start that the plot mutates, and the fixed window width is re-derived inconsistently. Near the data tail the exported alignment won't match what the user dragged. **(Critical)**
4. **State is not fully reset when loading a second LD file or video.** Stale sync offset, stale export selection, and overlays bound to now-missing channels persist silently. **(High)**
5. **Malformed/unsupported `.ld` files can crash the app** — `parse_data` has no try/except around `load_from_ld`, contradicting the project's own error-handling guidance. **(High)**

**Most important fixes:** Make every overlay's export path deterministic-from-time (use the GPS widget as the template); move export to a worker thread with an explicit cancel flag and a real error terminal-state; make the plot selection width-preserving and single-sourced; reset sync/selection/overlay-validity on every file (re)load; wrap LD parsing in error handling.

**Ready for further feature development?** Not yet without stabilization. The architecture is sound and worth preserving, but the export/sync correctness defects sit exactly on the critical path of the product. **Recommendation: Stabilize before new features** (see §12 final recommendation).

**Per-dimension assessment:**

| Dimension | Rating | Notes |
|---|---|---|
| Correctness | ⚠️ At risk | Export parity, sync quantization, state-reset, and unguarded parsing are real, reproducible defects. |
| Performance | ⚠️ Needs work | Per-frame font/gradient/path rebuilds, O(N²) GPS mapping, full-array plot rescans, O(N) Python `eval` per derived sample. |
| Security | ✅ Good | Formula sandbox is solid; no `shell=True`; subprocess uses arg lists. Minor DoS via `**` and large files. |
| Maintainability | 🟡 Mixed | Clean module split and theme system, but `main_window.py` is a 2763-line god-object; heavy duplication in settings/overlay paint code; cross-module private-attribute reach-ins. |
| UX | 🟡 Mixed | Good core workflow and a polished export dialog skeleton, but missing validation feedback, no error terminal-state, fragile reload behavior, abrupt nudge acceleration. |

---

## 2. Architecture Overview

**Main application flow:** `main.py` builds `QApplication`, applies the theme, optionally loads a `--config`, constructs `MainWindow`, optionally auto-loads `--ld-file` / `--video-file`, then `showMaximized()`. Workflow: **Load LD → Load Video → Parse → select plot channels → set video range (export in/out + duration) → drag the fixed-width plot window to set sync offset → Export.**

**Major components & responsibilities:**

- **`parsers/ldparser.py`** — MoTeC `.ld` binary parser (reverse-engineered struct unpacking). Lazy per-channel `data` property; tolerant of unknown channel types (`dtype=None` → raises `ValueError` on access).
- **`models/`** — `TelemetryData` (channel map, metadata, duration, derived-channel registry), `Channel` (numpy data + frequency → time-array interpolation), `OverlayInstance` (all per-overlay config as a flat attribute bag).
- **`utils/derived_channel.py`** — sandboxed formula evaluator (`ch("Name")` references). `utils/overlay_setup_config.py` — JSON setup serialization + base64 logo assets. `utils/theme.py` — centralized design tokens + QSS.
- **`widgets/`** — overlay painters (gauge, gg, gps, input_hud, bar, text, logo), plus the plot stack (`channel_plot`, `multi_channel_plot`) and `range_slider`, and `channel_selector` (fuzzy picker).
- **`views/`** — `MainWindow` (central orchestrator and single source of session state), `VideoPlayer` (QMediaPlayer + QGraphicsView scene holding overlay proxies + timeline), `SettingsPanel` (edits overlays through an `OverlayAdapter`), `export_dialog`, `derived_channel_dialog`.
- **`controllers/export_renderer.py`** — offline FFmpeg decode→paint→encode pipeline.

**Important state transitions / data flow:**

- **Sync:** range slider → `selection_changed`/`duration_changed` define the export segment & duration. The plot's fixed-width window → `selection_moved` → `MainWindow._on_plot_selection_moved` computes `sync_offset = plot_start - selection_start`. Every position tick updates overlays at `video_time + sync_offset`.
- **Export:** `render_export` decodes the segment as rawvideo (`-pix_fmt rgba`) via FFmpeg, and **per frame** calls back into `MainWindow._update_overlays_at_time(telemetry_time, for_export=True)`, renders each live overlay widget onto the frame with a preview→export coordinate scale, and pipes the result to a second FFmpeg encoder (which separately re-reads the source for audio).

**Architecture concerns:**

- **`MainWindow` is a god-object** holding all session state and the export driver, overlay registry, channel auto-mapping, and per-frame update fan-out. There is no session/state controller separating it from the views.
- **Overlay state is split** between `OverlayInstance` (config) and the `QGraphicsProxyWidget` on `VideoPlayer` (geometry/scale/opacity). Position/scale are NOT on the model and must be re-derived from the proxy at save time — a hidden dependency.
- **The export renderer reaches into live preview widgets and the VideoPlayer scene rect**, so export correctness is coupled to current preview geometry and the exact widget instances on screen.
- **State reset is inconsistent across entry points:** `_replace_overlay_setup` fully revalidates overlays, but `parse_data` (new LD) and `load_video_file` (new video) only partially reset — the root of several stale-state bugs.

---

## 3. Findings by Severity

### Critical

#### [Critical] Export does not match preview — history-driven overlays are non-deterministic
- **Category:** Critical Bug
- **Location:** `views/main_window.py:2134-2183` (`_update_overlays_at_time`); `widgets/gg_diagram.py:80-102`, `widgets/input_hud.py:47-72`, `widgets/text_overlay.py:41-59`
- **Issue:** The `for_export` branch only special-cases the gauge. GG / Input HUD / Text use the *same* incremental setters as preview, appending to rolling buffers keyed on whatever `time` values were previously fed.
- **Impact:** During export, frames are fed strictly monotonically from `start_time`, so the GG trail / input graph / text history graph start nearly empty and "grow in" over the first `tail_seconds`/`history_seconds` of *every* export — regardless of what preview showed. Two exports of the same segment differ if preview state differed. Directly violates AGENTS.md's determinism rule and the product's preview/export parity promise.
- **Reproduction:** Scrub to mid-lap so the GG trail is full in preview; export starting at that time; the first ~3 s of exported video shows the trail building from empty.
- **Recommendation:** Make each history widget deterministic-from-time. Add a `set_history_window(center_time, telemetry)` (or `for_export` path) that **rebuilds** the buffer from the telemetry source for `[time - window, time]` each frame, exactly as `gps_track.py` already does. Use GPS as the template.
- **Effort:** Large

#### [Critical] Input HUD steering smoothing and Text overlay mid-export resize break parity
- **Category:** Critical Bug
- **Location:** `widgets/input_hud.py:63-68` (IIR steering smoothing); `widgets/text_overlay.py:58,370-385` (`set_value` → `_fit_compact_width_to_text` → `setFixedSize`)
- **Issue:** (a) Steering is exponentially smoothed (`+= (target - cur) * 0.32`) per `set_inputs`, so the rendered value depends on the number/order of prior calls — different between irregular preview and monotonic export. (b) Text `set_value` resizes the widget mid-export; the renderer reads `widget.size()` each frame to position it, so the box width/position jitters frame-to-frame and triggers layout during render (which AGENTS.md warns against).
- **Impact:** Exported steering indicator and compact text overlays differ from preview and visibly twitch.
- **Reproduction:** Compact text overlay on a channel whose magnitude varies (e.g. "9"→"188"); export and watch the box shift.
- **Recommendation:** Add `for_export` paths: disable steering smoothing (set value directly) and skip `_fit_compact_width_to_text()` during export (size once to the max-width over the range before rendering).
- **Effort:** Medium

#### [Critical] Export runs synchronously on the GUI thread; dialog can be dismissed mid-render
- **Category:** Critical Bug
- **Location:** `views/main_window.py:2605-2704` (`export_video`/`start_export`); `controllers/export_renderer.py:254-316`; `views/export_dialog.py`
- **Issue:** `render_export` runs the full frame loop on the GUI thread inside `dialog.exec()`. The only thing pumping events is `QApplication.processEvents()` inside the progress/status callbacks (fired once per fully-rendered frame). `ExportDialog` overrides no `reject()`/`closeEvent()`, so Esc / window-close tears down the dialog while `start_export` keeps calling `dialog.set_progress/set_status/set_done_mode` on it. `processEvents()` re-entrancy can also dispatch a second export or a repaint mid-render.
- **Impact:** UI freezes ("Not Responding") between frames; closing the dialog leaves a runaway export and use-after-close access — possible crash. This is the unresolved item flagged in `PLAN.md`.
- **Reproduction:** Start a multi-minute export; press Esc. Dialog closes; render continues.
- **Recommendation:** Move `render_export` to a `QThread` worker; marshal progress/status/done/error via queued signals. Disable Export on first click; override `reject`/`closeEvent` to set the cancel flag and defer close while busy.
- **Effort:** Large

#### [Critical] Sync offset silently quantized/corrupted by per-plot width clamping
- **Category:** Critical Bug
- **Location:** `widgets/channel_plot.py:295-314` (`set_selection_window`), `406-429` (`_on_region_changed`/`_clamp_region`); consumed at `views/main_window.py:2282-2290` (`_on_plot_selection_moved`)
- **Issue:** `sync_offset = plot_start - selection_start`, but `plot_start` is mutated by clamping. At the right boundary `_clamp_region` shrinks the window's visible width instead of shifting the start left, and `set_selection_window` re-derives width from `_max_time_span()` (the full data span) rather than the authoritative export duration — so a fixed-duration window gets a different effective start than requested.
- **Impact:** The exported alignment doesn't match where the user dragged the window, especially near the data tail or when the export duration is a large fraction of the telemetry span. Misaligned overlays in the output.
- **Reproduction:** 0–100 s telemetry, 30 s export duration; drag the plot window fully right; the reported `start_time` no longer equals `target − sync`.
- **Recommendation:** Single-source the fixed width (= export duration). In `_clamp_region`, when `end > max_time`, shift **both** edges left by the overflow (preserve width); clamp start to `[min_time, max_time - width]`. Never re-derive width from `_max_time_span()`.
- **Effort:** Medium

#### [Critical] Malformed `.ld` file crashes the app / leaves half-initialized state
- **Category:** Critical Bug
- **Location:** `views/main_window.py:2331-2349` (`parse_data`); `parsers/ldparser.py:562-586` (`ldChan.data`)
- **Issue:** `parse_data` calls `TelemetryData()` then `load_from_ld()` with no try/except, despite AGENTS.md explicitly warning to wrap LD access. On failure the exception escapes the `clicked` slot and `_telemetry_data` is left non-None but invalid. Separately, `ldChan.data` catches its own `ValueError` (incl. "Not all data read!") but then **returns the truncated `_data` anyway**, so channels can silently carry wrong-length data.
- **Impact:** Selecting a corrupt/unsupported file crashes or leaves the app operating on broken data (Save Setup, math channels, export all act on it).
- **Reproduction:** Load a truncated `.ld`, click Parse.
- **Recommendation:** Wrap parsing in try/except → `QMessageBox.warning` + reset `_telemetry_data = None`. In `ldChan.data`, re-raise (or mark the channel invalid) instead of returning partial data.
- **Effort:** Small

### High

#### [High] New LD file does not reset sync/selection or revalidate overlays
- **Category:** Critical Bug
- **Location:** `views/main_window.py:2331-2349` (`parse_data`)
- **Issue:** Re-parsing replaces `_telemetry_data` but never resets `_sync_offset` / `_selection_start/_end` and never runs the overlay revalidation that `_replace_overlay_setup` (1961-1990) does. Overlays bound to channels absent in the new file stay enabled and silently read 0.0.
- **Impact:** Stale sync offset (wrong alignment) and silently-broken overlays after loading a second telemetry file.
- **Reproduction:** Parse A, set offset + a gauge on an A-only channel; load B (no such channel) and Parse.
- **Recommendation:** In `parse_data`, reset offset/selection and run `_map_channels()` + the same revalidation/disable pass as `_replace_overlay_setup`, then `_refresh_overlay_list()`.
- **Effort:** Medium

#### [High] New video keeps the previous video's export selection
- **Category:** Critical Bug
- **Location:** `views/main_window.py:2318-2329` (`load_video_file`); `views/video_player.py:375-383`
- **Issue:** `VideoPlayer.load_video` resets its internal selection to 0, but `MainWindow._selection_start/_end` are not reset, and `_on_video_duration_changed` (1882-1889) only re-seeds when the selection looks empty. A valid prior selection persists against the new (possibly shorter) video.
- **Impact:** Export range exceeds the new video duration → `total_frames` reads past EOF → truncated/zero-frame export.
- **Reproduction:** Load a 5-min video, set a range, load a 30-sec video.
- **Recommendation:** Reset `_selection_start = _selection_end = 0.0` in `load_video_file` so the duration handler re-seeds; clamp `end_time` to `min(end, duration)` in `export_video`.
- **Effort:** Small

#### [High] Range handles lock up at zero width (`setValues(0,0)` on load)
- **Category:** Critical Bug
- **Location:** `widgets/range_slider.py:166-174` (`mouseMoveEvent`), `119` (`_hit_test`); `views/video_player.py:382`
- **Issue:** When `start == end` (set explicitly on load, or by dragging handles together), `_hit_test` always resolves to "start", and the cross-clamp (`start ≤ end`, `end ≥ start`) pins both handles. The selection can't be widened by dragging.
- **Impact:** After loading a video — before `durationChanged` arrives — the range is `(0,0)` and undraggable; dragging handles together permanently traps them.
- **Reproduction:** Load a video and immediately try to drag the right handle out; or drag both handles together and try to separate them.
- **Recommendation:** When handles coincide, pick the hit handle by drag direction and let the active handle push past the other; don't clamp the active handle to a coincident stationary one.
- **Effort:** Medium

#### [High] Cancel/error/done export states inferred from widget enabled-state, not an explicit flag
- **Category:** Critical Bug
- **Location:** `views/main_window.py:2687-2700` (`cancel_export`, broad `except`); `views/export_dialog.py:192-205`
- **Issue:** Cancel decides "running vs close" via `dialog.export_button.isEnabled() is False`. After `set_busy(False)` (run in `finally`) re-enables Export, a Cancel click becomes "close". On error there is **no error terminal-state**: only `set_status(str(exc))` is shown under a half-full progress bar with Export/Cancel still live; the partial output `.mp4` is left on disk and no traceback is logged.
- **Impact:** Cancel may fail to stop a render or may close mid-render; failed exports leave a misleading half-full bar and a stray output file.
- **Reproduction:** Trigger an export error (e.g. non-writable output); observe the stuck dialog. Or click Cancel after an error and watch it just close.
- **Recommendation:** Track an explicit `_exporting` flag. Add a real `set_error_mode` (reset/redden progress, single "Close" action). On failure/cancel, delete the incomplete output file.
- **Effort:** Medium

#### [High] Gauge export ignores RPM clamp and flash-timer state
- **Category:** Critical Bug
- **Location:** `views/main_window.py:2123-2129`; `widgets/gauge_overlay.py:159-205,353-360`
- **Issue:** Export sets `widget._rpm = float(value)` directly (no clamp to `[min_rpm, max_rpm]` like `set_rpm`), and does not stop the 10 Hz flash timer or fix `_flash_on`. Redline segment color is `_flash_on`-dependent, and `_flash_on` holds whatever value it had when export began.
- **Impact:** Shift-light segments render nondeterministically lit/unlit across exported frames; out-of-range RPM spikes diverge from preview.
- **Reproduction:** RPM above `shift_end_rpm`; export; redline flashes randomly across frames.
- **Recommendation:** In the export branch, clamp RPM identically to `set_rpm`, stop `_flash_timer`, and derive flash deterministically (e.g. `int(frame_time*10) % 2`) or set it on. Replace the private-attribute reach-in with a public `set_rpm_immediate(value)`.
- **Effort:** Small

#### [High] `_update_overlays_at_time` reaches into gauge private internals
- **Category:** Maintainability
- **Location:** `views/main_window.py:2122-2132`
- **Issue:** Export branch mutates `widget._animation`, `widget._rpm`, `widget._needle_angle`, `widget._angle_for_rpm` directly. The `hasattr(..., "_animation")` guard hides breakage if those names change.
- **Impact:** Export gauge silently breaks (needle freezes) on any gauge-internal rename — a hidden cross-module dependency.
- **Recommendation:** Add `GaugeOverlay.set_rpm_immediate(value)` and call it.
- **Effort:** Small

#### [High] Per-frame font/gradient/path reconstruction in gauge paint
- **Category:** Performance
- **Location:** `widgets/gauge_overlay.py:299-593` (esp. `_draw_rpm_scale` builds a `QFont` **inside the per-tick loop** at ~434)
- **Issue:** Every `paintEvent` rebuilds ~8 gradients, two needle `QPainterPath`s, and constructs a fresh `QFont` per major tick (e.g. 12 fonts/frame) plus 3 in the center display. Driven at animation/export frame rates.
- **Impact:** Significant avoidable CPU during preview animation and every export frame.
- **Recommendation:** Cache fonts and the static needle path on the instance; rebuild only when radius/size changes; hoist the tick font out of the loop.
- **Effort:** Medium

#### [High] GPS `_mapped_point` recomputes window min/max per point → O(N²) per frame
- **Category:** Performance
- **Location:** `widgets/gps_track.py:384-415`
- **Issue:** `_mapped_point` computes `np.min/np.max` over the visible window every call, and `_mapped_visible_points` calls it once per visible point (plus the marker and `_heading_angle`).
- **Impact:** O(N²) per frame for dense GPS windows — heavy in preview and every export frame.
- **Recommendation:** Compute `x_min,y_min,max_range,center` once per `_update_display()` and store; reduce `_mapped_point` to an affine transform.
- **Effort:** Medium

#### [High] Plot y-range / view-window recompute scans the full telemetry array on every nudge/move
- **Category:** Performance
- **Location:** `widgets/multi_channel_plot.py:187-209` (`_update_y_ranges`); `widgets/channel_plot.py:330-346` (`_apply_view_window`)
- **Issue:** Each nudge tick / zoom does `mask = (time>=a)&(time<=b)` + `data[mask]` over the whole array per channel, then `min`/`max`. Runs on a 150 ms hold-timer and every wheel zoom.
- **Impact:** Visible stutter when nudging the sync window or zooming with many long channels (e.g. 5×180k points).
- **Recommendation:** Use `np.searchsorted` on the sorted time array to get index bounds and slice; cache slice min/max or a coarse envelope.
- **Effort:** Medium

### Medium

#### [Medium] `Channel.get_value_at_time` rebuilds the time array on every call
- **Category:** Performance
- **Location:** `models/channel.py:35-46`
- **Issue:** Every interpolation call invokes `get_time_array()`, which allocates `np.arange(len(data)) / frequency`. Called per overlay, per channel, per frame (preview + export).
- **Impact:** Repeated O(N) allocation in the hottest path; multiplied by overlay count and frame rate.
- **Recommendation:** Cache the time array on the `Channel` (lazily, invalidated if data/frequency change). Also guard empty data (`time_array[0]` IndexErrors on empty channels) and all-NaN in `min_value`/`max_value`.
- **Effort:** Small

#### [Medium] Derived-channel formula evaluated point-by-point with Python `eval`
- **Category:** Performance
- **Location:** `utils/derived_channel.py:95-128` (`evaluate_formula_samples`)
- **Issue:** Loops over every base-channel timestamp calling `eval(code)` + `get_value_at_time()` per referenced channel — O(N) Python `eval` for logs of 10^5–10^6 samples, on the GUI thread, with no progress. `_validate_inputs` runs it on Preview **and again** on Create.
- **Impact:** Modal dialog freezes for seconds–tens of seconds on large logs; doubled on Preview→Create.
- **Recommendation:** Vectorize — batch-interpolate each referenced channel onto `time_array` once, then evaluate the compiled expression against numpy arrays (numpy ops + `np.sqrt` etc.) in one shot. Reuse `_last_preview` in `_create`. Run off-thread with progress for the fallback path.
- **Effort:** Medium

#### [Medium] 1080p export forces 1920×1080 regardless of source aspect ratio
- **Category:** Critical Bug
- **Location:** `controllers/export_renderer.py:152-156`
- **Issue:** `scale_filter = "scale=1920:1080"` with no aspect preservation. A 4:3 or vertical/phone clip is stretched.
- **Impact:** Distorted output for any non-16:9 source on the "1080p" quality.
- **Reproduction:** Export a 4:3 or vertical video at 1080p.
- **Recommendation:** Use `scale=1920:1080:force_original_aspect_ratio=decrease` + `pad` (or scale by height only), and keep overlay coordinate scaling consistent with the padded frame.
- **Effort:** Small

#### [Medium] Export frame count rounding can drop/stall the last frame; selection unvalidated vs duration
- **Category:** Critical Bug
- **Location:** `controllers/export_renderer.py:163-167,254-262`
- **Issue:** `total_frames = int(round(duration_sel*fps))` can request one more frame than the decoder yields (loop breaks early on short read), so callback progress never hits 100% (only the post-loop forced `set_progress(100)` masks it). No clamp that `end_time ≤ video duration` when the selection came from a different video.
- **Impact:** Inconsistent last-frame inclusion; progress can stall before the forced 100%.
- **Recommendation:** Use a consistent floor/ceil; base progress on frames actually emitted; clamp `end_time` in `export_video`.
- **Effort:** Small

#### [Medium] Bar/Gauge value handling: dead None-check + magic `×100` heuristic + None into widgets
- **Category:** Critical Bug
- **Location:** `views/main_window.py:2117-2154`
- **Issue:** Bar: `if value is not None and bar_max > 1.5 and value <= 1.5: value *= 100` — the None-check is dead (`.get(..., 0.0)`), and the heuristic silently multiplies any legitimate value ≤1.5 by 100. Gauge: passes `None` into `set_rpm/set_speed` when the value is missing; also `set_speed` is fed the **RPM** channel value (center readout shows RPM labeled km/h).
- **Impact:** Wrong bar magnitudes for channels straddling 1.5; potential None into setters; gauge center number is RPM, not speed.
- **Recommendation:** Drive scaling from explicit units/config, not magnitude; sanitize None to a numeric default; wire a real speed channel to `set_speed`.
- **Effort:** Medium

#### [Medium] `set_data` finite-filtering hides telemetry dropouts and can crash on mismatched lengths
- **Category:** Critical Bug
- **Location:** `widgets/channel_plot.py:212-241`
- **Issue:** `finite_mask = isfinite(data) & isfinite(time)` requires equal lengths (a derived channel with a different sample count raises `ValueError`). Dropping NaN samples reconnects the curve across gaps, so sensor dropouts render as straight interpolated lines.
- **Impact:** NaN/dropout regions are visually hidden; mismatched-length inputs crash `set_data`.
- **Recommendation:** Guard equal lengths (log + reject mismatches); keep NaNs in the y-array so pyqtgraph breaks the line at gaps; only drop non-finite *time* values.
- **Effort:** Medium

#### [Medium] Backward scrub clears history buffers (GG/Input/Text)
- **Category:** UX
- **Location:** `widgets/gg_diagram.py:88-93`, `widgets/input_hud.py:56-61`, `widgets/text_overlay.py:46-51`
- **Issue:** `if timestamp < last_time - 0.05: buffer.clear()`. Any backward movement >50 ms wipes the entire trail/graph, which then rebuilds forward.
- **Impact:** Scrubbing backward shows an empty/rebuilding graph instead of the correct windowed history — wrong for an analysis tool. (Same root cause as the export-parity defect.)
- **Recommendation:** Rebuild from telemetry for `[time-window, time]` on any jump (GPS pattern), don't clear-and-refill.
- **Effort:** Medium

#### [Medium] Bar overlay: no NaN/inf sanitize; `set_range` allows inverted/zero ranges
- **Category:** Critical Bug
- **Location:** `widgets/bar_overlay.py:37-44,85-96`
- **Issue:** NaN passes through `set_value`; `_normalized_value` only guards `max==min`, so NaN propagates and the bar shows "nan" text. `set_range` doesn't validate `min<max`.
- **Recommendation:** Add a `_safe_float` sanitize (as gg/input/text do); validate/normalize ranges in `set_range`.
- **Effort:** Small

#### [Medium] No validation for text/bar format strings or GG axis transforms
- **Category:** UX
- **Location:** `views/settings_panel.py:233-237,342-346,475-485,944-950`; GG transform at `views/main_window.py:142-174`
- **Issue:** `text_format`/`bar_value_format` accept arbitrary `str.format` templates committed without validation (`{value:.1q}`, `{speed}`, unbalanced braces fail at paint time). GG transforms silently fall back to identity on error with no UI feedback — unlike the validated derived-channel dialog.
- **Impact:** Invalid input silently breaks the overlay at render/export time with no entry-point feedback.
- **Recommendation:** Validate on change (test-format with a sample value; reuse the safe-AST check for transforms); show inline error / red border; ensure the renderer guards bad formats so export can't crash.
- **Effort:** Medium

#### [Medium] Fuzzy channel picker: full re-score+sort per keystroke; hard 80-item cap with no "N more"
- **Category:** Performance / UX
- **Location:** `widgets/channel_selector.py:39-94,149-207`; `views/derived_channel_dialog.py:315-324`; AGENTS.md:122-124
- **Issue:** Every keystroke re-scores all channels and full-sorts (not top-K), with no debounce. The model is capped at `max_results=80` with no indication results were truncated, conflicting with the documented requirement to preserve selected channels outside the limit (relevant for the derived-dialog list).
- **Impact:** Typing lag with hundreds–thousands of channels; channels past the cap appear missing.
- **Recommendation:** `heapq.nlargest(max_results, ...)`; ~80–120 ms debounce; force-include the currently-selected channel; show a "+N more — refine search" hint.
- **Effort:** Medium

#### [Medium] Divide-by-zero / NaN derived samples dropped silently with only a "valid X of Y" hint
- **Category:** UX
- **Location:** `utils/derived_channel.py:113-126`; `views/derived_channel_dialog.py:402-406`
- **Issue:** Per-sample exceptions/non-finite → `np.nan`; Create succeeds as long as ≥1 sample is finite. A mostly-divide-by-zero formula creates a mostly-NaN channel with no warning.
- **Recommendation:** Warn (require confirmation) when the valid fraction is low; surface the dominant failure cause.
- **Effort:** Small

#### [Medium] Auto play→pause prime on media load races (audio pop / possible playing state)
- **Category:** Critical Bug
- **Location:** `views/video_player.py:184-188` (`_on_media_status_changed`)
- **Issue:** On `LoadedMedia`, `play()` then `QTimer.singleShot(0, pause)` to force a first frame. Under load the pause can lag (audible blip, button flicker); repeated `LoadedMedia` stacks pending pauses and thrashes playback state.
- **Recommendation:** Mute during the prime and guard it to fire once per source; prefer rendering the first frame via `setPosition` without `play()`.
- **Effort:** Small

#### [Medium] Loading a new video calls `_sync_video_layout()` before media is loaded → stale scene rect
- **Category:** Critical Bug
- **Location:** `views/video_player.py:375-383`
- **Issue:** `load_video` synchronously lays out using `_video_item.sceneBoundingRect()` from the *previous* video (native size not yet known); range slider max isn't reset until `durationChanged`.
- **Impact:** New video shown at wrong scale/overlay positions until a manual resize; range can clamp to the old duration.
- **Recommendation:** Reset slider range and item size in `load_video`; defer layout to `nativeSizeChanged`/`LoadedMedia`.
- **Effort:** Medium

#### [Medium] Hold-to-accelerate nudge jumps 1.0 s → 10.0 s with no ramp; Shift never accelerates
- **Category:** UX
- **Location:** `widgets/multi_channel_plot.py:222-232,317-323`
- **Issue:** After a 3 s hold, steps go from ~6.7 s/s to ~67 s/s with no intermediate ramp; fine positioning past 3 s is impossible without releasing.
- **Recommendation:** Graduated ramp (1→2→5→10 s); optionally accelerate Shift mode.
- **Effort:** Small

#### [Medium] Repeated `QFont`/gradient/pixmap construction on hot paint paths (all overlays)
- **Category:** Performance
- **Location:** `widgets/bar_overlay.py:123-194`, `widgets/gps_track.py:333-380`, `widgets/text_overlay.py` (`T.font(...)` in paint), `widgets/logo_overlay.py:64-72`
- **Issue:** Each `paintEvent` constructs new fonts (bar ×2, gps ×3, text ×4–6) and the logo re-scales its pixmap with `SmoothTransformation` every frame, though content changes only on setters.
- **Recommendation:** Cache fonts and the scaled logo pixmap as instance attributes; memoize `T.font(size, weight)`.
- **Effort:** Medium

#### [Medium] Temp asset dir never cleaned up (per-run leak)
- **Category:** Performance
- **Location:** `views/main_window.py:913` (`tempfile.mkdtemp`)
- **Issue:** Created in `__init__`, written to by logo assets, never removed (no `closeEvent`).
- **Recommendation:** `shutil.rmtree(..., ignore_errors=True)` in `closeEvent`, or hold a `TemporaryDirectory` for the window lifetime.
- **Effort:** Small

#### [Medium] Heavy duplication in settings panel and overlay background rendering
- **Category:** Maintainability
- **Location:** `views/settings_panel.py` (6+ near-identical color-button handlers; min/max clamp copy-pasted 4× with differing epsilons; many duplicated range-spin rows); background-card paint duplicated across `gg/gps/input_hud/text/bar/logo` with subtly different border-alpha formulas
- **Recommendation:** Extract `_make_color_button`, `_make_range_row`, a single `_clamp_max_above_min`; add `widgets/_paint_utils.draw_overlay_card(...)`.
- **Effort:** Medium

#### [Medium] `summarize_values` returns `None` min/max → latent `:.3f` format crash
- **Category:** Maintainability
- **Location:** `utils/derived_channel.py:131-145`; `views/derived_channel_dialog.py:401-406`
- **Issue:** Guarded today by `_validate_inputs` rejecting zero-valid, but the public contract (`None` min/max) is a landmine for any other caller formatting with `:.3f`.
- **Recommendation:** Return `nan` with an explicit valid flag, or have `_preview` handle `None`.
- **Effort:** Small

### Low

#### [Low] LD file handle never closed in `read_ldfile`
- **Category:** Maintainability
- **Location:** `parsers/ldparser.py:616-619`
- **Issue:** `head_ = ldHead.fromfile(open(f_, "rb"))` — the file object is never closed (relies on GC).
- **Recommendation:** Use a `with` block.
- **Effort:** Small

#### [Low] `Config.load` failure silently ignored by `main.py`
- **Category:** UX
- **Location:** `config.py:64-78`; `main.py:29-30`
- **Issue:** `config.load(path)` returns `False` on a missing/invalid file; `main.py` ignores the return, so a typo'd `--config` is silently dropped.
- **Recommendation:** Warn on failure (stderr / status bar).
- **Effort:** Small

#### [Low] Dead/contradictory shift-light geometry line in gauge
- **Category:** Maintainability
- **Location:** `widgets/gauge_overlay.py:353-354`
- **Issue:** `seg_centre_deg = _SEG_RING_START - ...` is immediately overwritten by a hardcoded `68 - ...`, so the documented `_SEG_RING_START` constant has no effect and the ring isn't top-symmetric as documented.
- **Recommendation:** Remove the dead line or derive `68` from named constants and fix the docs.
- **Effort:** Small

#### [Low] `_format_time` has no hour rollover and truncates seconds
- **Category:** UX
- **Location:** `views/video_player.py:208-211`
- **Issue:** A 75-minute video shows `75:00`; seconds truncate (`59.9`→`59`).
- **Recommendation:** Add `H:MM:SS` for `seconds ≥ 3600`.
- **Effort:** Small

#### [Low] `get_frame_at_time` is a stub returning an empty `QImage`
- **Category:** Maintainability
- **Location:** `views/video_player.py:414-415`
- **Recommendation:** Implement via `QVideoSink` frame grab or remove and route callers through the renderer.
- **Effort:** Small

#### [Low] Logo pixmap re-scaled every paint; GG tail re-strokes every segment per frame
- **Category:** Performance
- **Location:** `widgets/logo_overlay.py:64-72`; `widgets/gg_diagram.py:236-254`
- **Recommendation:** Cache the scaled logo (invalidate on path/size change); the GG per-segment fade is acceptable but should use the true frame time.
- **Effort:** Small

#### [Low] Checkbox `stateChanged` compared to enum `.value`; brittle if ever tri-state
- **Category:** Maintainability
- **Location:** `views/main_window.py:2193-2219`
- **Recommendation:** Read `checkbox.isChecked()` in the slot.
- **Effort:** Small

#### [Low] Silent `except Exception: pass` around qtawesome icon helpers
- **Category:** Maintainability
- **Location:** `views/settings_panel.py:66-91`
- **Recommendation:** Log instead of `pass` (matches the project's "log, don't crash" convention).
- **Effort:** Small

#### [Low] Scattered hardcoded hex in overlays despite the theme mandate
- **Category:** Maintainability
- **Location:** `widgets/input_hud.py:21,142-144` (`#3ecf8e`/`#e74c4c` = `T.SUCCESS`/`T.ERROR`), `bar_overlay.py:29`, `text_overlay.py:29`, `export_dialog.py:151-163`, `derived_channel_dialog.py:260`
- **Recommendation:** Promote the shared instrument palette into `theme.py`; use `T.SUCCESS`/`T.ERROR`; add `SUCCESS_HOVER` / text-on-accent tokens.
- **Effort:** Medium

---

## 4. Subsystem Review

### Startup and configuration
**Solid:** Clean `argparse`; theme applied before window; lazy `MainWindow` import. `Config` provides class-constant defaults + JSON overrides.
**Risks:** `Config.load` failure is silently swallowed (Low). `_load_default_overlay_setup` runs in `__init__` *before* `_setup_ui`, and on failure pops a `QMessageBox` parented to a not-yet-built window, then starts with no overlays.
**Improve:** Surface config/setup load failures; defer the warning until UI exists; ship a hard-coded fallback overlay set.

### Telemetry parsing (`ldparser.py`)
**Solid:** Lazy per-channel reads; tolerant `dtype=None` for unknown types; robust `decode_string` (utf-8 → latin-1 fallback); datetime parse has a fallback format.
**Risks:** `ldChan.data` swallows `ValueError` and returns possibly-truncated data (Critical contributor). File handle leak in `read_ldfile` (Low). `frompd`/`write` use `Date.now()`-style `datetime.datetime.now()` — fine for export, irrelevant to read path. The `__main__` block imports pandas/matplotlib (dev-only).
**Improve:** Re-raise/flag bad channels; `with open(...)`.

### Telemetry data model (`telemetry_data.py`)
**Solid:** Clear separation of parsed vs derived channels; derived registry with definitions; `get_values_at_time` swallows per-channel `ValueError` to `None`.
**Risks:** `duration` derived from the **first** channel only — wrong if channels have different lengths/rates. `sys.path.insert` hack on every `load_from_ld`. No reset of derived channels on reload (handled by caller, but fragile).
**Improve:** Compute duration as max over channels; import the parser normally.

### Channel interpolation (`channel.py`)
**Solid:** Correct clamp-to-ends + `np.interp`; `float()` casts for Qt.
**Risks:** `get_time_array()` rebuilt every call (Medium perf); empty-data IndexError; all-NaN `min/max` warnings.
**Improve:** Cache time array; guard empty/all-NaN.

### Derived channels (`derived_channel.py`)
**Solid:** Genuinely safe — AST node allow-list, name allow-list, `ch()` arg validation, `{"__builtins__": {}}`, non-finite → NaN, per-sample exceptions → NaN. Good unit tests (incl. `__import__` rejection, divide-by-zero→NaN).
**Risks:** O(N) Python `eval` per sample (Medium perf); evaluated twice (Preview+Create); `**` allows cheap DoS (`9**9**9`) per sample.
**Improve:** Vectorize; reuse preview; bound exponents.

### Video player (`video_player.py`)
**Solid:** QGraphics scene with overlay proxies; overlay timer only while playing; drag-to-reposition.
**Risks:** play→pause prime race (Medium); synchronous layout on stale scene rect during `load_video` (Medium); `get_frame_at_time` stub (Low); `_format_time` no hours (Low); overlay re-clamp coupled to play-state timer.
**Improve:** Defer layout to native-size callbacks; mute+guard the prime.

### Timeline and range slider (`range_slider.py`)
**Solid:** Clear handle/playhead model; pixel↔value mapping.
**Risks:** **Zero-width lockup** (High); ambiguous hit-test when handles/playhead coincide (first-match order); track click is hardwired to seek.
**Improve:** Direction-aware hit-test + push-past; nearest-by-distance handle pick.

### Plotting and telemetry sync (`channel_plot.py`, `multi_channel_plot.py`)
**Solid:** Linked x-axes; `setClipToView(True)`; fixed-width sync window concept; keyboard nudging.
**Risks:** **Sync-offset width clamping** (Critical); full-array y-range rescans (High perf); follower-region updates on every move event (Medium); NaN-dropping `set_data` hides gaps + mismatched-length crash (Medium); recenter coupled to `_lock_window` (Medium).
**Improve:** Single-source width + width-preserving clamp; `searchsorted` slicing; update followers on `RegionChangeFinished`.

### Overlay widgets
**Solid:** GPS is the **reference** — recomputes purely from the current time window (deterministic). Consistent value-setter pattern; design-system palette.
**Risks:** Export parity broken for GG/Input/Text (Critical); gauge flash/clamp (High); per-frame font/gradient/path/pixmap allocation (High/Medium perf); GPS O(N²) mapping (High perf); bar NaN/range (Medium); gauge dead geometry line (Low); duplicated background cards (Medium).
**Improve:** Refactor history widgets to GPS's stateless-from-time model; cache paint resources; share a card helper.

### Settings panel (`settings_panel.py`)
**Solid:** Single `OverlayAdapter` indirection; no direct model/state mutation; theme-driven QSS.
**Risks:** No format/transform validation (Medium); heavy duplication (Medium); stale position label (Medium); dead backward-compat slider label updated every drag (Low); silent icon helpers (Low).
**Improve:** Inline validation; extract shared builders.

### Export dialog (`export_dialog.py`)
**Solid:** Clean progress/cancel/done skeleton; theme-consistent (mostly).
**Risks:** No error terminal-state; no `reject`/`closeEvent` guard; cancel role inferred from button-enabled (High); progress bar lies on failure; hardcoded `#4edfac`/`#fff` (Low).
**Improve:** Add explicit error mode + `_exporting` flag; guard close while busy.

### Export renderer (`export_renderer.py`)
**Solid:** Arg-list subprocess (no shell); ffprobe with clear errors; rawvideo RGBA pipe; preview→export coordinate scaling; faststart/shortest; cancel-poll; separate audio map.
**Risks:** 1080p aspect distortion (Medium); frame-count rounding/EOF (Medium); synchronous on GUI thread (Critical); depends on live preview widget instances + scene rect (architecture); broad failure handling leaves partial files.
**Improve:** Aspect-safe scale; worker thread; deterministic widget seeding.

### Theme / design consistency (`theme.py`, `design.md`)
**Solid:** Genuinely centralized tokens + QSS; channel palette; documented. Color helper tests pass.
**Risks:** Overlays still scatter one-off hex that duplicate tokens (Low); instrument palette duplicated across gps/gauge with matching hex but no shared source.
**Improve:** Promote the instrument palette into `theme.py`.

### Tests and validation
**Solid:** 11 unit tests pass; cover formula safety (incl. `__import__` rejection, divide-by-zero→NaN), config round-trip, setup serialization.
**Risks:** **`pytest` is not installed** though AGENTS.md/README document `uv run pytest` (tests only run via `unittest`). No tests for sync-offset math, range-slider bounds, export range, interpolation edge cases, parser failures, or overlay scaling.
**Improve:** Add `pytest` to dev deps (or update docs to `unittest`); expand coverage (§8).

---

## 5. Performance Review

**Known/likely bottlenecks:**
- **Per-frame paint allocation** (gauge fonts-in-loop + ~8 gradients + paths; bar/gps/text fonts; logo re-scale) — hits both preview animation and every export frame. *(High/Medium)*
- **GPS `_mapped_point` O(N²)** per frame for dense windows. *(High)*
- **`Channel.get_value_at_time` rebuilds the time array** every call, ×overlays ×frames. *(Medium)*
- **Plot y-range/view recompute scans full arrays** on every nudge/zoom. *(High)*
- **Derived channel O(N) Python `eval`** per sample, run twice, on the GUI thread. *(Medium)*
- **Fuzzy picker** full re-score+sort per keystroke. *(Medium)*

**Export performance:** Synchronous on GUI thread; each frame does a full overlay fan-out + multiple `widget.render()` + `image.copy()`. The history widgets' incremental appends also make it stateful.

**Recommendations (highest ROI first):**
1. Cache the `Channel` time array (one-line-ish, hot path).
2. Switch plot range/view recompute to `np.searchsorted` slicing.
3. Cache paint resources (fonts/gradients/paths/logo pixmap) per widget; precompute GPS window bounds once.
4. Vectorize derived-channel evaluation; reuse preview result on Create.
5. Move export to a worker thread (also fixes responsiveness) and pre-seed history widgets deterministically.

---

## 6. Security & Safety Review

**Formula evaluation:** ✅ Strong. `utils/derived_channel.py` restricts AST nodes, names, and `ch()` args, runs with `{"__builtins__": {}}`, and the test suite confirms `__import__("os")` is rejected. No attribute/subscript/comprehension/lambda nodes are allowed. The GG transform path (`main_window.py:142-174`) uses a similar allow-list. **Residual risk:** `**` permits cheap DoS (`9**9**9`) evaluated per-sample/per-frame — bound exponent magnitude.

**File handling:** Paths come from native dialogs / CLI args. `write_asset` sanitizes filenames (alnum + `._-`) and prefixes with an id — good against traversal. `Config`/setup writes create parent dirs. Output path is user-chosen via dialog. No path traversal vectors of concern for a desktop tool.

**Subprocess / FFmpeg:** ✅ All invocations use argument **lists** (no `shell=True`), so no shell-injection even with odd filenames. Missing `ffmpeg`/`ffprobe` is caught (`FileNotFoundError` → `ExportError`). **Note:** errors are surfaced as raw FFmpeg stderr — verbose but local-only.

**Config / setup safety:** JSON only (no pickle/eval); schema-version checked; base64 assets decoded in try/except. Loading an untrusted setup file is low-risk; a huge embedded base64 asset is a memory concern (below).

**Logging / privacy:** `ldparser.ldChan.data` `print()`s channel internals on parse error to stdout; otherwise little logging. No telemetry/PII is sent anywhere (fully offline). Low concern.

**DoS / malformed input resilience:** ⚠️ Weakest area. No size/sanity caps on `.ld` files, no guard against pathological derived formulas (`**`), no cap on embedded asset size, and malformed LD can crash (`parse_data`, Critical). A truncated file yields silently-wrong data (`ldChan.data`).

**Recommendations:** Wrap parsing; cap embedded asset size; bound formula exponents; consider basic sanity limits on channel counts/lengths.

---

## 7. UX Review

**Workflow strengths:** The numbered Load → Parse → select → range → sync → Export flow is coherent and matches the docs. The fixed-width-window sync metaphor is elegant. The export dialog has a real progress/cancel/done skeleton. Overlays are drag-positionable with a settings panel per type. Keyboard nudging with documented step sizes is a nice touch.

**Confusing / fragile workflows:**
- **File reorder / reload:** loading a second LD or video keeps stale sync/selection and silently-broken overlays (Critical/High). Users can't tell the offset is wrong.
- **Sync precision:** the offset can be silently altered near the data tail (Critical), and the nudge jumps to 10 s steps abruptly (Medium).
- **Range setup:** handles can lock at zero width (High); the track is seek-only with no discoverable way to grab a buried handle.

**Missing feedback states:**
- No **error terminal-state** in export (stuck dialog, lying progress bar) (High).
- Derived-channel / GG-transform / format-string errors are **silent** at entry; they fail later at render (Medium).
- Long operations (derived eval, export) freeze the UI with no responsive progress (Critical/Medium).
- Mostly-NaN derived channels created with no warning (Medium).

**Error message quality:** Mixed — the derived-channel dialog gives good `FormulaError` text; elsewhere errors are absent or raw FFmpeg dumps. Make them actionable and consistent.

**Export UX:** Good bones; needs threading, an error state, a robust cancel, output cleanup on failure, and aspect-correct 1080p.

**Sync UX:** Add an on-screen offset readout sanity check, a graduated nudge ramp, and ensure the window can't be silently clamped.

**Overlay customization UX:** Strong settings coverage; needs format/transform validation and a clearer position readout.

**Accessibility / readability:** Dark theme with good contrast tokens; preview should faithfully represent export (currently it doesn't for history overlays). `_format_time` mis-displays hour-plus clips.

**Recommended UI improvements (priority):** error terminal-state + responsive export (P0/P1); reset-on-reload (P0); inline validation (P1); graduated nudge + handle fixes (P1); time format + config/setup warnings (P2).

---

## 8. Test Coverage Recommendations

Current tests cover formula safety and config/setup serialization. Add (all are pure-logic-friendly, runnable headless with `QT_QPA_PLATFORM=offscreen` where Qt is needed):

- **Channel interpolation edge cases:** clamp at both ends; empty data; single-sample; all-NaN min/max; cached time-array correctness after data change.
- **Derived channels:** valid math; vectorized vs per-sample equivalence; invalid formula; missing channel; divide-by-zero→NaN; non-finite→NaN; mismatched-rate references.
- **Sync offset:** `sync_offset = plot_start - selection_start` correctness, including at the data tail (width-preserving clamp) — regression for the Critical bug.
- **Export range:** `total_frames` at exact-integer and fractional `duration*fps`; `end_time` clamped to video duration; zero/negative selection rejected.
- **Range slider:** zero-width handling (regression); handle crossing; clamp at min/max; pixel↔value round-trip.
- **Overlay coordinate scaling:** `_build_overlay_items` normalized position + preview→export scale across resolutions and aspect ratios (incl. 4:3/vertical 1080p).
- **Config save/load:** round-trip; bad-JSON path returns False; overlay-position persistence.
- **Parser failures:** truncated file; unknown channel type skipped; "not all data read" surfaces (not silently truncated).
- **FFmpeg failures:** `ffprobe`/`ffmpeg` missing → `ExportError`; non-zero return → stderr surfaced; cancel mid-loop cleans up.
- **History-widget determinism:** feeding the same `[t-window, t]` produces identical buffer state regardless of prior calls (regression for export parity).
- **UI state transitions (where feasible):** load A→load B resets sync/selection/overlay validity; export error → error mode; cancel sets the flag.

Also: **add `pytest` to dev dependencies** (or change the docs to `python -m unittest`) so the documented command works.

---

## 9. Prioritized Todo List

## P0 - Must Fix Before More Features

- [x] **Make overlay export deterministic and preview-faithful**
  - Files: `widgets/gg_diagram.py`, `widgets/input_hud.py`, `widgets/text_overlay.py`, `views/main_window.py:2134-2183`, `controllers/export_renderer.py`
  - Why: Exported GG/Input/Text graphs build up from empty and vary run-to-run; the product's core promise is broken.
  - Suggested fix: Add a `set_history_window(center_time, telemetry)` (or `for_export`) path that rebuilds each buffer from telemetry for `[t-window, t]` (GPS pattern); disable Input HUD steering smoothing for export; skip Text `setFixedSize` during export.
  - Acceptance: Exporting the same segment twice (from different preview states) produces byte-identical overlay frames; the first export frame already shows the full trail/graph.

- [ ] **Run export on a worker thread with a real cancel + error state**
  - Files: `views/main_window.py:2605-2704`, `views/export_dialog.py`, `controllers/export_renderer.py`
  - Why: UI freezes; dialog can be dismissed mid-render (use-after-close); no error terminal-state; cancel inferred from button-enabled.
  - Suggested fix: `QThread` worker emitting progress/status/done/error; explicit `_exporting` flag; `set_error_mode`; guard `reject`/`closeEvent` while busy; delete partial output on failure/cancel.
  - Acceptance: UI stays responsive during a long export; Cancel reliably stops it and cleans up; failure shows a clear error with a single Close action; no stray output file remains.

- [ ] **Fix sync-offset width clamping (single-source, width-preserving)**
  - Files: `widgets/channel_plot.py:295-314,406-429`, `widgets/multi_channel_plot.py:214-220`, `views/main_window.py:2282-2290`
  - Why: The exported alignment doesn't match the dragged window near the data tail.
  - Suggested fix: Store the fixed width once (= export duration); in `_clamp_region` shift both edges by the overflow; clamp start to `[min, max-width]`; never re-derive width from `_max_time_span()`.
  - Acceptance: For any drag position, `plot_start - selection_start` equals the visible offset; the window width never collapses at the boundary.

- [ ] **Reset state on every file (re)load**
  - Files: `views/main_window.py:2318-2349`, `views/video_player.py:375-383`
  - Why: Stale sync offset, stale export selection, and silently-broken overlays after loading a second LD/video.
  - Suggested fix: In `parse_data` reset offset/selection + run the `_replace_overlay_setup` revalidation/disable pass; in `load_video_file` reset `_selection_start/_end`; clamp `end_time` to the new duration.
  - Acceptance: Loading B after A re-seeds selection to B's full duration, zeroes offset, and disables overlays referencing channels absent in B.

- [ ] **Guard LD parsing; stop returning truncated channel data**
  - Files: `views/main_window.py:2331-2349`, `parsers/ldparser.py:562-586`
  - Why: Malformed files crash the app or yield silently-wrong data.
  - Suggested fix: try/except around `load_from_ld` → warning + reset to clean no-data state; in `ldChan.data` re-raise/flag instead of returning partial data.
  - Acceptance: A corrupt/truncated `.ld` shows an actionable error and leaves the app usable; partial channels are skipped, not silently truncated.

- [ ] **Fix range-slider zero-width lockup**
  - Files: `widgets/range_slider.py:119,166-174`
  - Why: Users can be unable to set an export range.
  - Suggested fix: Direction-aware hit-test when handles coincide; allow the active handle to push past the other; don't clamp the active handle to a coincident stationary one.
  - Acceptance: From `(0,0)` the range can be widened by dragging either handle; merged handles can always be separated.

## P1 - Should Fix Soon

- [ ] **Cache `Channel` time array + vectorize derived-channel eval**
  - Files: `models/channel.py:35-46`, `utils/derived_channel.py:95-128`, `views/derived_channel_dialog.py:347-414`
  - Why: Hot-path allocation and O(N) Python `eval` (run twice) freeze the UI on large logs.
  - Suggested fix: Lazily cache the time array; batch-interpolate references onto `time_array` and evaluate the compiled expr against numpy arrays; reuse `_last_preview` in `_create`.
  - Acceptance: Interpolation does no per-call allocation; deriving a channel on a 10^6-sample log completes quickly and only once per Preview/Create.

- [ ] **Cache paint resources + precompute GPS window bounds**
  - Files: `widgets/gauge_overlay.py:299-593`, `widgets/gps_track.py:384-415`, `widgets/bar_overlay.py`, `widgets/text_overlay.py`, `widgets/logo_overlay.py`
  - Why: Per-frame font/gradient/path/pixmap rebuilds and O(N²) GPS mapping slow preview and export.
  - Suggested fix: Cache fonts/gradients/paths (rebuild on size change); compute GPS `x_min/y_min/max_range/center` once per `_update_display`; cache the scaled logo.
  - Acceptance: Measurable drop in paint time; GPS mapping is O(N).

- [ ] **Switch plot range/view recompute to `searchsorted` slicing**
  - Files: `widgets/multi_channel_plot.py:187-209`, `widgets/channel_plot.py:330-346`
  - Why: Full-array rescans stutter during nudge/zoom with long sessions.
  - Acceptance: Nudging the sync window with 5×180k-point channels is smooth.

- [ ] **Add input validation with inline feedback (formats + GG transforms)**
  - Files: `views/settings_panel.py:233-237,342-346,475-485`, `views/main_window.py:142-174`
  - Why: Invalid input silently breaks overlays at render/export.
  - Suggested fix: Test-format with a sample value; reuse the safe-AST check for transforms; show red border/error; ensure the renderer guards bad formats.
  - Acceptance: Invalid format/transform is rejected at entry with a clear message; export never crashes on a bad format.

- [ ] **Aspect-correct 1080p export + consistent frame count**
  - Files: `controllers/export_renderer.py:152-167`
  - Suggested fix: `scale=...:force_original_aspect_ratio=decrease` + `pad`; consistent floor/ceil for `total_frames`; progress from emitted frames.
  - Acceptance: 4:3/vertical clips export without stretching; progress reaches 100% via callbacks.

- [ ] **Fix gauge export determinism + remove private reach-in**
  - Files: `widgets/gauge_overlay.py:159-205,353-360`, `views/main_window.py:2122-2132`
  - Suggested fix: `GaugeOverlay.set_rpm_immediate(value)` (clamped); stop flash timer / derive flash from frame time.
  - Acceptance: Redline segments render consistently across frames; no MainWindow access to gauge privates.

- [ ] **Graduated nudge ramp + slider hit-test**
  - Files: `widgets/multi_channel_plot.py:222-232,317-323`, `widgets/range_slider.py:103-125`
  - Acceptance: Holding an arrow ramps smoothly (1→2→5→10 s); nearest handle is selected when handles/playhead coincide.

- [ ] **Bar/text NaN handling + `set_data` gap preservation**
  - Files: `widgets/bar_overlay.py:37-96`, `widgets/channel_plot.py:212-241`
  - Acceptance: NaN renders as a placeholder/gap, not "nan"; telemetry dropouts show as breaks; mismatched-length inputs are rejected with a log, not a crash.

## P2 - Nice To Have / Cleanup

- [ ] **De-duplicate settings/overlay code**
  - Files: `views/settings_panel.py`, new `widgets/_paint_utils.py`
  - Suggested fix: `_make_color_button`, `_make_range_row`, `_clamp_max_above_min`, `draw_overlay_card`.
  - Acceptance: Color buttons / range rows / clamps / background cards each have one implementation.

- [ ] **Promote instrument palette into `theme.py`; remove scattered hex**
  - Files: `utils/theme.py`, `widgets/input_hud.py`, `widgets/bar_overlay.py`, `widgets/text_overlay.py`, `widgets/gps_track.py`, `views/export_dialog.py`
  - Acceptance: No overlay defines a hex that duplicates a theme token; `T.SUCCESS`/`T.ERROR` used in input HUD.

- [ ] **Temp-dir cleanup, LD file handle, config/setup warnings, time format, gauge dead line**
  - Files: `views/main_window.py:913`, `parsers/ldparser.py:616-619`, `config.py`/`main.py`, `views/video_player.py:208-211`, `widgets/gauge_overlay.py:353-354`
  - Acceptance: No leaked temp dirs; files closed; load failures warned; hour-plus clips show `H:MM:SS`; gauge ring driven by the named constant.

- [ ] **Add `pytest` dependency and expand test suite (§8)**
  - Files: `pyproject.toml`/`requirements.txt`, `tests/`
  - Acceptance: `uv run pytest` works; sync/range/export/interpolation/parser/determinism regressions covered.

- [ ] **Compute `TelemetryData.duration` over all channels; import parser normally**
  - Files: `models/telemetry_data.py:34-73`
  - Acceptance: Duration reflects the longest channel; no `sys.path` mutation.

---

## 10. Quick Wins

- Cache the `Channel` time array (one change, hot-path win). *(P1, Small)*
- Wrap `load_from_ld` in try/except + reset to clean state. *(P0, Small)*
- Reset `_selection_start/_end` and `_sync_offset` in `load_video_file`/`parse_data`. *(P0, Small)*
- `scale=...:force_original_aspect_ratio=decrease` + `pad` for 1080p. *(P1, Small)*
- Add `GaugeOverlay.set_rpm_immediate()` and remove the private reach-in. *(P1, Small)*
- Delete the dead `seg_centre_deg = 68 ...` gauge line. *(P2, Small)*
- `with open(...)` in `read_ldfile`; `closeEvent` rmtree for the temp asset dir. *(P2, Small)*
- Warn (don't silently ignore) on `--config` load failure. *(P2, Small)*
- Use `checkbox.isChecked()` instead of enum-value comparison. *(P2, Small)*
- Log instead of `pass` in the qtawesome icon helpers. *(P2, Small)*

---

## 11. Open Questions

1. **Speed channel:** The gauge's center readout is fed the **RPM** channel value but labeled km/h. Is a dedicated speed channel intended (wire `set_speed` to it), or is the center readout meant to show RPM?
2. **`×100` bar heuristic:** Should bar scaling be driven by explicit channel units/config instead of the magic `value ≤ 1.5 → ×100` rule? What real channels motivated it?
3. **Export execution model:** `PLAN.md` asks to "finalize one clean export model." Confirm the target is a dedicated worker thread (recommended) vs single-thread + event pumping.
4. **Session persistence:** Should sync offset / selection / loaded files persist across runs (a project/session file), or remain ephemeral as today?
5. **Telemetry-only video:** Is exporting overlays without a base video (e.g. transparent/solid background) a desired mode? It affects how reset/validation should behave.
6. **Large-file limits:** Are there expected upper bounds on `.ld` size / channel count to inform DoS/sanity caps?
7. **Test framework:** Standardize on `pytest` (add the dep) or `unittest` (fix the docs)?

---

## 12. Final Recommendation

**Stabilize before new features.** The architecture is sound, the sandbox and theme systems are genuinely good, and the code compiles/lints/tests cleanly — but the most serious defects (export non-determinism / preview mismatch, synchronous export with an unguarded dialog, silent sync-offset quantization, and incomplete state reset on reload) sit squarely on the product's critical path and would undermine confidence in any feature built on top of them. Land the six P0 items (each is small-to-medium except the export-thread/determinism work), add regression tests for sync/export/reload, and then proceed with feature work on a trustworthy foundation.

---

## 13. Validation Commands Run

| Command | Result |
|---|---|
| `uv run python -m py_compile main.py config.py views/*.py controllers/export_renderer.py widgets/*.py models/*.py parsers/*.py utils/*.py` | ✅ Pass (exit 0) |
| `uv run ruff check .` | ✅ "All checks passed!" |
| `uv run pytest` | ❌ `Failed to spawn: pytest` — **pytest not installed** (documented in AGENTS.md/README but absent from the environment) |
| `uv run python -m pytest` | ❌ `No module named pytest` |
| `QT_QPA_PLATFORM=offscreen uv run python -m unittest discover -s tests -v` | ✅ **11 tests, OK** (0.033s) |

`ruff format --check .` was not run separately; `ruff check` covers lint. The full app was not launched (no display / sample `.ld`+video in scope); findings are from static review plus the validation above.
