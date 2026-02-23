# Telemetry Overlay Application - Development Plan

## Project Overview

A PyQt6-based desktop application for parsing MoTeC `.ld` telemetry files and overlaying real-time telemetry data onto video recordings.

## Phase 1: Project Structure & Dependencies

```
telemetry_overlay/
├── main.py                    # Application entry point
├── requirements.txt           # Dependencies
├── config.py                  # Configuration/settings management
├── parsers/
│   ├── __init__.py
│   ├── ldparser.py           # Forked/modified ldparser
│   └── gps_parser.py         # GPS-specific parsing utilities
├── models/
│   ├── __init__.py
│   ├── telemetry_data.py     # Data container classes
│   └── channel.py            # Channel data wrapper
├── widgets/
│   ├── __init__.py
│   ├── rpm_gauge.py          # Tachometer/speedometer widget
│   ├── gg_diagram.py         # G-force circle diagram
│   ├── pedal_bar.py          # Throttle/brake vertical bars
│   ├── gps_track.py          # GPS track map widget
│   ├── channel_plot.py       # Generic channel plot with moving window
│   └── overlay_widget.py     # Container for draggable overlays
├── views/
│   ├── __init__.py
│   ├── main_window.py        # Main application window
│   ├── video_player.py       # Video player with overlay support
│   └── settings_panel.py     # Left-side settings drawer
├── controllers/
│   ├── __init__.py
│   ├── data_controller.py    # Data loading/syncing logic
│   └── playback_controller.py # Video/telemetry sync controller
└── utils/
    ├── __init__.py
    ├── video_exporter.py     # FFmpeg-based video export
    └── math_utils.py         # Calculations (interpolation, etc.)
```

### Dependencies
```
PyQt6>=6.4.0
PyQt6-QtMultimedia>=6.4.0
numpy>=1.21.0
pyqtgraph>=0.13.0
opencv-python>=4.5.0  # For video frame processing
ffmpeg-python>=0.2.0  # For video export
```

---

## Phase 2: ldparser Modifications for GPS Support

The current ldparser already extracts channels. GPS channels typically named:
- `GPS Latitude` (degrees)
- `GPS Longitude` (degrees)
- `GPS Speed` (km/h)
- `Acc G Lat` / `Acc G Long` (G-forces)

### Required Changes:
1. Add explicit GPS channel detection in `ldData` class
2. Add convenience method to get interpolated GPS coordinates at any time index
3. Handle coordinate transformation for track map rendering (relative positions)

---

## Phase 3: Widget Implementation

### 3.1 RPM Gauge Widget (`widgets/rpm_gauge.py`)
- Custom `QWidget` subclass using `QPainter`
- Semicircular design (270° arc)
- Color zones: 0-3k (blue), 3k-6k (green), 6k-9k (yellow), 9k-15k (red)
- Major tick marks every 3000 RPM with labels
- Minor tick marks every 1000 RPM
- Needle with smooth animation
- Digital readout in center

### 3.2 G-G Diagram Widget (`widgets/gg_diagram.py`)
- Circular scatter plot using pyqtgraph
- X-axis: Longitudinal G (braking/acceleration)
- Y-axis: Lateral G (left/right cornering)
- Fixed circle boundaries (e.g., ±2G)
- Current position as larger red dot
- Trail of last N points (fading)
- Optional: Draw ideal friction circle

### 3.3 Pedal Bar Widget (`widgets/pedal_bar.py`)
- Two vertical bars side-by-side
- Throttle: 0-100%, green gradient
- Brake: 0-100%, red gradient
- Percentage label inside bar
- Smooth transitions

### 3.4 GPS Track Widget (`widgets/gps_track.py`)
- 2D plot using pyqtgraph
- Shows track segment: current_time ± 10 seconds
- Track rendered as continuous line
- Current position: red circle marker
- Auto-scale view to fit visible segment
- Coordinate normalization for display

---

## Phase 4: Video Player with Overlay

### 4.1 Video Player (`views/video_player.py`)
- Use `QGraphicsView` + `QGraphicsScene` architecture
- `QGraphicsVideoItem` for video rendering
- Custom `QGraphicsItem` subclasses for overlays
- Overlay widgets rendered with transparency

### 4.2 Overlay Widget System (`widgets/overlay_widget.py`)
- Base class for all overlay elements
- Supports drag-and-drop positioning
- Serializable position/size for persistence
- Click to select → opens settings panel
- Properties: position (x,y), scale, opacity

---

## Phase 5: Main UI Layout

```
┌─────────────────────────────────────────────────────────────────┐
│ [LD File...] [Video File...] [Parse] [Sync] [Export]            │
├─────────────────────────────────────────────────────────────────┤
│                                                                 │
│                    ┌─────────────────────┐                      │
│                    │                     │  ┌──────┐             │
│                    │   VIDEO PLAYER      │  │RPM   │             │
│                    │   WITH OVERLAYS     │  │Gauge │             │
│                    │                     │  ├──────┤             │
│                    │                     │  │G-G   │             │
│                    │                     │  │Diag  │             │
│                    │                     │  ├──────┤             │
│                    └─────────────────────┘  │Pedals│             │
│                                             └──────┘             │
├─────────────────────────────────────────────────────────────────┤
│ Channel Selection: [x] RPM [x] Speed [x] Throttle [ ] Brake...  │
├─────────────────────────────────────────────────────────────────┤
│                                                                 │
│   ┌─────────────────────────────────────────────────────────┐   │
│   │  CHANNEL PLOTS WITH MOVING WINDOW                       │   │
│   │  ════════════════════|═══════════════════════════════   │   │
│   │                       ▲                                  │   │
│   │              Current playback position                   │   │
│   └─────────────────────────────────────────────────────────┘   │
│                                                                 │
│  [◀◀] [▶/❚❚] [▶▶]  ──●───────────────  Speed: 1.0x  [Export]   │
│                     Timeline                                    │
└─────────────────────────────────────────────────────────────────┘
```

---

## Phase 6: Data Synchronization & Playback

### 6.1 Time Sync Controller (`controllers/playback_controller.py`)
- Store offset between video time and telemetry time
- User adjusts sync point manually
- Interpolate telemetry values at any video timestamp
- Handle different sampling rates per channel

### 6.2 Channel Selection & Plotting
- Multi-select list of available channels
- Each selected channel renders in subplot
- Moving vertical line shows current position
- User can zoom/pan on plots
- Double-click to set sync point

---

## Phase 7: Video Export

### 7.1 Export Process (`utils/video_exporter.py`)
1. User selects video portion (start/end markers)
2. Application renders each frame with overlay
3. Use FFmpeg to encode to MP4/H.264
4. Progress dialog with cancel option

### 7.2 Frame Rendering
- Extract frame from video at timestamp
- Render overlay widgets to QImage
- Composite overlay onto video frame
- Pass to FFmpeg encoder

---

## Phase 8: Settings Panel (Left Drawer)

### 8.1 Overlay Settings
- Opens when overlay widget is clicked
- Contains:
  - Position sliders (X, Y)
  - Scale slider
  - Opacity slider
  - Channel binding dropdown
  - Color/theme options
  - Enable/disable toggle

### 8.2 Global Settings
- Default overlay positions
- Color themes
- Export quality settings

---

## Implementation Order

| Phase | Task | Est. Effort |
|-------|------|-------------|
| 1 | Project setup, dependencies | 1 day |
| 2 | ldparser GPS modifications | 1 day |
| 3.1 | RPM Gauge widget | 2 days |
| 3.2 | G-G Diagram widget | 1 day |
| 3.3 | Pedal Bar widget | 0.5 day |
| 3.4 | GPS Track widget | 1.5 days |
| 4 | Video player with overlay support | 2 days |
| 5 | Main UI layout | 1 day |
| 6 | Data sync & playback | 2 days |
| 7 | Video export | 2 days |
| 8 | Settings panel | 1 day |
| **Total** | | **~14 days** |

---

## Key Technical Decisions

1. **pyqtgraph** for plots - better performance than matplotlib for real-time updates
2. **QGraphicsView** architecture for video - enables transparent overlay rendering
3. **FFmpeg subprocess** for video export - reliable, widely supported
4. **JSON** for saving/loading overlay configurations
5. **Linear interpolation** for telemetry values between samples
