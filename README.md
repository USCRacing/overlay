# Telemetry Overlay Application

A PyQt6-based desktop application for parsing MoTeC `.ld` telemetry files and overlaying real-time telemetry data onto video recordings.

## Features

- Parse MoTeC LD telemetry files with GPS support
- Visualize telemetry data:
  - **RPM Gauge**: Semicircular tachometer with color-coded zones (blue/green/yellow/red)
  - **G-G Diagram**: Lateral and longitudinal G-force scatter plot with trail history
  - **Pedal Bars**: Throttle and brake position indicators
  - **GPS Track**: Track map showing current position ± 10 seconds
- Video player with overlay support
- Drag-and-drop overlay positioning
- Video export with overlays (MP4/H.264)
- Variable playback speed (0.5x - 2.0x)
- Time synchronization between video and telemetry

## Installation

```bash
pip install -r requirements.txt
```

## Usage

```bash
python main.py
```

Command line options:
```bash
python main.py --ld-file path/to/data.ld --video-file path/to/video.mp4
```

## Project Structure

```
├── main.py              # Entry point
├── config.py            # Application configuration
├── parsers/
│   ├── ldparser.py      # MoTeC LD file parser
│   └── gps_parser.py    # GPS coordinate utilities
├── models/
│   ├── telemetry_data.py
│   └── channel.py
├── widgets/
│   ├── rpm_gauge.py     # Tachometer widget
│   ├── gg_diagram.py    # G-force diagram
│   ├── pedal_bar.py     # Throttle/brake bars
│   ├── gps_track.py     # GPS track map
│   └── channel_plot.py  # Time-series plot
├── views/
│   ├── main_window.py   # Main application window
│   ├── video_player.py  # Video player with overlays
│   └── settings_panel.py # Overlay settings drawer
├── controllers/
│   ├── data_controller.py
│   └── playback_controller.py
└── utils/
    ├── math_utils.py
    └── video_exporter.py
```

## Requirements

- Python 3.10+
- PyQt6
- pyqtgraph
- numpy
- opencv-python
- ffmpeg-python
