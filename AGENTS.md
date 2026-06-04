# AGENTS.md - Guidelines for Coding Agents

## Project Overview

Telemetry Overlay Application - A PyQt6-based desktop application for parsing MoTeC `.ld` telemetry files and overlaying real-time telemetry data onto video recordings.

## Current Product State (2026-06)

- Video timeline uses a dual-handle range slider for export in/out selection.
- Telemetry sync uses a fixed-width selection window in plots:
  - Video range defines duration.
  - Plot window movement defines sync offset.
- Export uses offline FFmpeg rendering (`controllers/export_renderer.py`) and burns overlays into output video.
- Export dialog supports progress, cancel, and done mode (`views/export_dialog.py`).
- UI chrome uses the shared theme constants in `utils/theme.py` and the visual direction in `design.md`.
- Overlay customization includes Gauge, text, bar, Input HUD, GG, GPS, and logo overlays.
- Text overlays can show embedded history graphs with configurable ranges and grid lines.
- Channel selection uses searchable/fuzzy channel pickers and plot channel checkboxes.
- Users can create derived math channels with `views/derived_channel_dialog.py` and
  `utils/derived_channel.py`.

## Build/Run Commands

```bash
# Install dependencies (using uv)
uv sync

# Run the application
uv run main.py

# Run with command line arguments
uv run main.py --ld-file path/to/data.ld --video-file path/to/video.mp4

# Run with custom config
uv run main.py --config path/to/config.json

# Byte-compile key files for quick validation
uv run python -m py_compile main.py config.py views/main_window.py views/settings_panel.py views/video_player.py controllers/export_renderer.py widgets/*.py models/*.py parsers/*.py utils/*.py
```

## Testing

Pytest is available for focused unit tests:

```bash
# Run all tests (when implemented)
uv run pytest

# Run derived-channel tests
uv run pytest tests/test_derived_channel.py

# Run a single test file
uv run pytest tests/test_channel.py

# Run a single test with verbose output
uv run pytest tests/test_channel.py::test_get_value_at_time -v
```

## Linting/Formatting

```bash
# Linting with ruff
uv run ruff check .

# Check formatting
uv run ruff format --check .

# Format with ruff when intentionally updating style
uv run ruff format .
```

## Project Structure

```
├── main.py              # Entry point
├── config.py            # Application configuration (class constants)
├── parsers/             # LD file and GPS parsing
│   ├── ldparser.py      # MoTeC LD file parser (modified from gotzl/ldparser)
│   └── gps_parser.py    # GPS coordinate utilities
├── models/              # Data containers
│   ├── telemetry_data.py
│   └── channel.py
│   └── overlay_instance.py   # Overlay config/state model
├── widgets/             # UI widgets for overlays and plots
│   ├── gauge_overlay.py # Combined RPM/speed gauge overlay
│   ├── gg_diagram.py    # G-force diagram (pyqtgraph)
│   ├── bar_overlay.py   # Generic telemetry bar overlay
│   ├── input_hud.py     # Throttle/brake/steering HUD
│   ├── logo_overlay.py  # Image/logo overlay
│   ├── gps_track.py     # GPS track map
│   ├── text_overlay.py  # Generic telemetry text overlay
│   ├── channel_plot.py  # Time-series plot with selection region
│   ├── multi_channel_plot.py # Stacked linked telemetry plots
│   └── range_slider.py  # Video range + playhead control
├── views/               # Main UI components
│   ├── main_window.py   # QMainWindow
│   ├── derived_channel_dialog.py # Math channel builder dialog
│   ├── video_player.py  # QGraphicsView + QMediaPlayer
│   ├── settings_panel.py
│   └── export_dialog.py # Export options/progress dialog
├── controllers/         # Export logic
│   └── export_renderer.py # FFmpeg offline frame renderer
└── utils/               # Helper functions
    ├── derived_channel.py # Safe formula evaluation for math channels
    └── theme.py        # Shared application theme/style constants
```

## Sync and Export Behavior

1. User sets video segment with range handles in `VideoPlayer`.
2. Plot selection window uses the same duration and can be moved to align telemetry.
3. `MainWindow` computes `sync_offset` from plot-window position and updates overlays at `video_time + sync_offset`.
4. Export renders selected video segment frame-by-frame and draws overlays via QWidget rendering.
5. Export pipeline maps overlay coordinates from preview scene bounds to export frame size.

## Derived Channels and Plot Selection

1. Parse telemetry before enabling math channel creation.
2. Derived formulas must reference real channels with `ch("Channel Name")` and are evaluated
   by the restricted AST path in `utils/derived_channel.py`.
3. Derived channels are stored on `TelemetryData`, then the channel map, settings panel channel
   pickers, and plot checkbox list are refreshed.
4. Plot checkboxes should preserve selected channels while filtering search results, including
   selected channels that are outside the current result limit.

## Code Style Guidelines

### Imports

```python
# Standard library first
import json
import math
import sys
import os

# Third-party next
import numpy as np
from PyQt6.QtWidgets import QWidget, QVBoxLayout
from PyQt6.QtCore import Qt, QTimer
from PyQt6.QtGui import QPainter, QColor

# Local imports last (use relative imports within packages)
from .channel import Channel
```

### Naming Conventions

- **Classes**: PascalCase (e.g., `GaugeOverlay`, `TelemetryData`, `VideoPlayer`)
- **Functions/Methods**: snake_case (e.g., `load_from_ld`, `get_value_at_time`)
- **Private attributes**: `_leading_underscore` (e.g., `self._rpm`, `self._channels`)
- **Properties**: `@property` decorator for getters, no underscore in public access
- **Constants**: UPPER_SNAKE_CASE at class level (e.g., `WINDOW_MIN_WIDTH`, `DARK_BG_COLOR`)
- **Qt signals**: snake_case (e.g., `position_changed`, `state_changed`)

### Formatting

- Maximum line length: 100 characters
- Use 4 spaces for indentation (no tabs)
- Blank lines between class methods
- Group related imports together

### Types

- Use numpy arrays for telemetry data: `np.ndarray`
- Use float for time values (seconds)
- Qt types: `QColor`, `QSizeF`, etc. from appropriate modules
- No type hints currently in codebase, but can be added gradually

### Error Handling

- Wrap external library calls in try/except
- Return sensible defaults on failure
- Log errors rather than crashing when non-critical

```python
# Example: Skip channels with unsupported data types
try:
    data = chan.data
except (ValueError, AttributeError):
    continue  # Skip this channel
```

### Qt-Specific Patterns

- Always call `super().__init__(parent)` in widget constructors
- Use signals/slots for cross-component communication
- QPainter widgets: override `paintEvent`, call `painter.setRenderHint(QPainter.RenderHint.Antialiasing)`
- For properties used in animations, create getter/setter pairs:

```python
def get_rpm(self):
    return self._rpm

def set_rpm_property(self, value):
    self._rpm = value
    self.update()

rpm = property(get_rpm, set_rpm_property)
```

### Color Scheme

- Application colors and control dimensions should come from `utils/theme.py`.
- Overlay-specific instrument colors should follow `design.md` when possible.
- Background: `#1a1a1a` (dark gray)
- Text: `#ffffff` (white)
- Accent: `#ff6b35` (orange)
- Grid lines: `#333333`
- RPM zones: blue `#3498db`, green `#2ecc71`, yellow `#f1c40f`, red `#e74c3c`

### Data Flow

1. User loads LD file → `TelemetryData.load_from_ld()` parses channels
2. User loads video → `VideoPlayer.load_video()` sets up QMediaPlayer
3. User clicks Parse → Channels become available for selection
4. Optional math channels are added through `DerivedChannelDialog`
5. Video playback → `position_changed` signal updates overlays and plots
6. Overlays interpolate channel values at current time using `Channel.get_value_at_time()`

### Common Pitfalls

- Qt signals pass arguments (e.g., `clicked` passes a bool). Use `lambda:` to ignore
- `QGraphicsVideoItem.setSize()` requires `QSizeF`, not `QSize`
- `QMediaPlayer.setSource()` requires `QUrl.fromLocalFile(path)`, not raw path
- LD parser may fail on unknown channel types - catch ValueError when accessing `chan.data`
- Avoid triggering QWidget animation paths during export frame rendering (can cause recursive repaint warnings)
- Keep preview-space vs export-space coordinate scaling explicit when overlaying on exported frames
- QtAwesome icons are part of the UI dependencies; keep `qtawesome` in sync with toolbar/settings changes.
- When adding channel UI, use `widgets/channel_selector.py` instead of raw combo boxes for long channel lists.
