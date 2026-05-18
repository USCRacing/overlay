# Overlay Design System

This file captures the current Ferrari gauge direction so the rest of the overlay widgets
can be updated with the same visual language.

## Visual Direction

The overlay style should feel like a modern motorsport instrument cluster: dark glass,
precise yellow/orange telemetry accents, restrained labels, and high-contrast values
that stay readable over video.

Use `utils/theme.py` for application chrome. Widget-specific rendering can define local
`QColor` constants when the values are part of the instrument design, but avoid
scattering one-off hex values through paint code.

## Palette

| Role | Color | Usage |
|---|---:|---|
| Outer glass | `#080808` to `#1E1E1E` | Radial gauge bezels, deep surfaces |
| Dial surface | `#101010` to `#232323` | Inner widget backgrounds |
| Primary value | `#E6E6E6` | Large numeric telemetry values |
| Secondary label | `#BFBFBF` | Units such as `km/h` |
| Muted label | `#888888` | Small scale captions |
| Warm tick | `#EACB5C` | RPM ticks and gauge scale marks |
| Shift yellow | `#F2D86B` | Early shift-light segment color |
| Shift orange | `#FF9A3C` | Late shift-light segment color |
| Shift red | `#E83030` | Redline / warning segment color |
| Needle orange | `#FF8C3A` | Active pointer / motion highlight |

## Typography

Use a short system-safe font stack:

```python
["Inter", "Helvetica Neue", "Arial"]
```

Text hierarchy:

- Primary values: bold, centered, large enough to read at export resolution.
- Units: regular weight, directly under the value, smaller and muted.
- Captions: small, muted, positioned inside the widget shape without crowding the value.
- Avoid explanatory text inside overlays. Labels should identify telemetry, not explain the UI.

## Geometry

Build widgets from relative geometry so they scale cleanly:

- Base all paint geometry on `min(width, height)` and a central radius.
- Keep circular gauges square with `heightForWidth`.
- Leave a small transparent margin for antialiasing and glow.
- Clamp overlay placement using scaled proxy bounds, so `100%` reaches the video edge.
- Favor compact controls and fixed-format dimensions for settings-panel widgets.

## Gauge Pattern

For circular gauges:

- Use layered radial gradients: outer bezel, inner dial, vignette, telemetry marks,
  pointer, then readout.
- Draw ticks and labels on a consistent sweep, with major/minor tick weights.
- Keep the value readout centered and give it enough vertical rhythm for value, unit, and caption.
- Keep animated needles fast and damped. The Ferrari gauge uses a short `OutQuad` animation.
- For export rendering, stop animations and set final values directly before painting frames.

## Shift Lights

Shift lights should be optional and configurable:

- Enabled/disabled per overlay.
- Start and end RPM define the active range.
- Yellow segments progressively fill between start RPM and the late-shift threshold.
- Orange segments light near the upper range.
- Red segments light and flash at the end RPM.
- Yellow, orange, and red colors should be user-editable from the settings panel.

## Settings Panel

Every custom visual element should have controls in the overlay edit panel when it affects output:

- Text fields for visible labels and units.
- Checkboxes for optional rendered elements.
- Spin boxes for numeric ranges.
- Color buttons for user-facing palette choices.
- Keep labels short: `Start`, `End`, `Show shift lights`, `Pick Red Color`.

## Widget Update Checklist

When updating another overlay:

1. Move reusable style values to constants near the top of the widget.
2. Add setter methods for anything the settings panel should control.
3. Store user-editable values on `OverlayInstance`.
4. Expose those values through `OverlayAdapter`.
5. Add a type-specific section in `SettingsPanel`.
6. Verify with `uv run python -m py_compile` for changed modules.
