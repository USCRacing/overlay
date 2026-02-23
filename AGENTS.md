# AGENTS.md - Guidelines for Coding Agents

## Project Overview

Telemetry Overlay Application - A PyQt6-based desktop application for parsing MoTeC `.ld` telemetry files and overlaying real-time telemetry data onto video recordings.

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
```

## Testing

No test framework is currently set up. When adding tests:

```bash
# Run all tests (when implemented)
uv run pytest

# Run a single test file
uv run pytest tests/test_channel.py

# Run a single test with verbose output
uv run pytest tests/test_channel.py::test_get_value_at_time -v
```

## Linting/Type Checking

```bash
# Type checking with mypy (if installed)
uv run mypy .

# Linting with ruff (if installed)
uv run ruff check .

# Format with ruff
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
├── widgets/             # UI widgets for overlays and plots
│   ├── rpm_gauge.py     # Tachometer (QPainter-based)
│   ├── gg_diagram.py    # G-force diagram (pyqtgraph)
│   ├── pedal_bar.py     # Throttle/brake bars
│   ├── gps_track.py     # GPS track map
│   └── channel_plot.py  # Time-series plot
├── views/               # Main UI components
│   ├── main_window.py   # QMainWindow
│   ├── video_player.py  # QGraphicsView + QMediaPlayer
│   └── settings_panel.py
├── controllers/         # Data/playback logic
└── utils/               # Helper functions
```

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

- **Classes**: PascalCase (e.g., `RpmGauge`, `TelemetryData`, `VideoPlayer`)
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

- Background: `#1a1a1a` (dark gray)
- Text: `#ffffff` (white)
- Accent: `#ff6b35` (orange)
- Grid lines: `#333333`
- RPM zones: blue `#3498db`, green `#2ecc71`, yellow `#f1c40f`, red `#e74c3c`

### Data Flow

1. User loads LD file → `TelemetryData.load_from_ld()` parses channels
2. User loads video → `VideoPlayer.load_video()` sets up QMediaPlayer
3. User clicks Parse → Channels become available for selection
4. Video playback → `position_changed` signal updates overlays and plots
5. Overlays interpolate channel values at current time using `Channel.get_value_at_time()`

### Common Pitfalls

- Qt signals pass arguments (e.g., `clicked` passes a bool). Use `lambda:` to ignore
- `QGraphicsVideoItem.setSize()` requires `QSizeF`, not `QSize`
- `QMediaPlayer.setSource()` requires `QUrl.fromLocalFile(path)`, not raw path
- LD parser may fail on unknown channel types - catch ValueError when accessing `chan.data`
