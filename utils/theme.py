"""
Centralized design system for the Telemetry Overlay application.

All colors, spacing, typography, and QSS are defined here and consumed by every
widget, view, and painter. Changing a token here changes it everywhere.
"""

from pathlib import Path

from PyQt6.QtGui import QColor, QPalette, QFont
from PyQt6.QtWidgets import QApplication


CHECKMARK_ICON = (Path(__file__).resolve().parents[1] / "assets" / "icons" / "check.svg").as_posix()


# ---------------------------------------------------------------------------
# Color tokens
# ---------------------------------------------------------------------------

# Surfaces
BG_APP = "#111214"  # window background
BG_PANEL = "#18191d"  # panel / card background
BG_SURFACE = "#1f2126"  # elevated surface (toolbar, header)
BG_INPUT = "#16181c"  # input field background
BG_HOVER = "#2a2c33"  # hover state
BG_ACTIVE = "#252830"  # pressed / active state

# Borders
BORDER_SUBTLE = "#2a2d35"  # very light dividers
BORDER_DEFAULT = "#363940"  # normal borders

# Text
TEXT_PRIMARY = "#f0f2f5"
TEXT_SECONDARY = "#8b909e"
TEXT_MUTED = "#555b6a"
TEXT_DISABLED = "#3d4150"
TEXT_ON_ACCENT = "#ffffff"

# Accent — orange (primary interactive)
ACCENT = "#ff6b35"
ACCENT_HOVER = "#ff8555"
ACCENT_MUTED = "#4d2510"  # very dark orange for backgrounds

# Data / info accent — cyan (used for playhead, data cursors, links)
DATA_CYAN = "#29b6d4"
DATA_CYAN_DIM = "#0d3d47"

# Status
SUCCESS = "#3ecf8e"
SUCCESS_HOVER = "#4edfac"
WARNING = "#f5a623"
ERROR = "#e74c4c"
INFO = "#29b6d4"

# Plot-specific
PLOT_BG = "#111214"
PLOT_GRID = "#252830"  # major grid lines
PLOT_GRID_MINOR = "#1a1c22"  # minor / subtle grid
PLOT_AXIS_TEXT = "#8b909e"

# Channel palette — colors for stacked telemetry channels
CHANNEL_COLORS = [
    "#ff6b35",  # orange
    "#29b6d4",  # cyan
    "#3ecf8e",  # green
    "#f5a623",  # amber
    "#b48eff",  # purple
    "#f06292",  # pink
    "#4fc3f7",  # light blue
    "#aed581",  # lime
    "#ffd54f",  # yellow
    "#ff8a65",  # salmon
]

# RPM zone colors — single gradient band (green → red)
RPM_ZONE_SAFE = "#3ecf8e"
RPM_ZONE_MID = "#f5a623"
RPM_ZONE_HIGH = "#ff6b35"
RPM_ZONE_LIMIT = "#e74c4c"

# Instrument overlay palette — motorsport glass/dial rendering from design.md
INSTRUMENT_GLASS_EDGE = "#080808"
INSTRUMENT_GLASS_DARK = "#0d0d0d"
INSTRUMENT_GLASS_MID = "#161616"
INSTRUMENT_GLASS_TOP = "#1e1e1e"
INSTRUMENT_DIAL_DARK = "#101010"
INSTRUMENT_CENTER_DARK = "#0e0e0e"
INSTRUMENT_DIAL_BASE = "#141414"
INSTRUMENT_DIAL_MID = "#1a1a1a"
INSTRUMENT_DIAL_TOP = "#232323"
INSTRUMENT_DIAL_HIGHLIGHT = "#242424"
INSTRUMENT_PRIMARY_VALUE = "#e6e6e6"
INSTRUMENT_BRIGHT_VALUE = "#f6f7fb"
INSTRUMENT_SECONDARY_LABEL = "#bfbfbf"
INSTRUMENT_MUTED_LABEL = "#888888"
INSTRUMENT_WARM_TICK = "#eacb5c"
INSTRUMENT_WARM_LABEL = "#f5d76e"
INSTRUMENT_SHIFT_YELLOW = "#f2d86b"
INSTRUMENT_SHIFT_ORANGE = "#ff9a3c"
INSTRUMENT_SHIFT_RED = "#e83030"
INSTRUMENT_NEEDLE_ORANGE = "#ff8c3a"
INSTRUMENT_NEEDLE_LIGHT = "#ff9f50"
INSTRUMENT_NEEDLE_DARK = "#cc5010"
INSTRUMENT_SEGMENT_OFF = "#2c2c2c"
INSTRUMENT_HUB_OUTER = "#3a3a3a"
INSTRUMENT_HUB_BORDER = "#555555"
INSTRUMENT_BAR_DEFAULT = "#2ecc71"
INSTRUMENT_INPUT_BG = "#090a0c"
INSTRUMENT_TEXT_BG = "#000000"
INSTRUMENT_SPEED_BADGE_BG = "#f5f6f7"
INSTRUMENT_SPEED_BADGE_TEXT = "#202124"
INSTRUMENT_SPEED_BADGE_LABEL = "#5f6368"

# ---------------------------------------------------------------------------
# Spacing / geometry tokens
# ---------------------------------------------------------------------------

RADIUS_SM = 3
RADIUS_MD = 6
RADIUS_LG = 10

SPACING_XS = 2
SPACING_SM = 4
SPACING_MD = 8
SPACING_LG = 16
SPACING_XL = 24

CONTROL_HEIGHT_SM = 24
CONTROL_HEIGHT_MD = 30
CONTROL_HEIGHT_LG = 38

PANEL_WIDTH = 300  # right inspector panel minimum width
TOOLBAR_HEIGHT = 44

# ---------------------------------------------------------------------------
# Typography helpers
# ---------------------------------------------------------------------------


def font(size: int = 12, weight: QFont.Weight = QFont.Weight.Normal, mono: bool = False) -> QFont:
    """Return a QFont using the platform system sans-serif (or monospace) stack."""
    families = (
        ["SF Mono", "Menlo", "Consolas", "monospace"]
        if mono
        else ["Inter", "Segoe UI", "Helvetica Neue", "Arial"]
    )
    f = QFont(families[0])
    f.setFamilies(families)
    f.setPointSize(size)
    f.setWeight(weight)
    return f


def font_label() -> QFont:
    return font(10, QFont.Weight.Normal)


def font_value() -> QFont:
    return font(11, QFont.Weight.DemiBold)


def font_section_title() -> QFont:
    return font(10, QFont.Weight.Medium)


def font_mono() -> QFont:
    return font(10, mono=True)


# ---------------------------------------------------------------------------
# Qt Palette
# ---------------------------------------------------------------------------


def build_palette() -> QPalette:
    p = QPalette()

    def _set(
        role: QPalette.ColorRole, color: str, group: QPalette.ColorGroup = QPalette.ColorGroup.All
    ):
        p.setColor(group, role, QColor(color))

    R = QPalette.ColorRole
    G = QPalette.ColorGroup

    _set(R.Window, BG_APP)
    _set(R.WindowText, TEXT_PRIMARY)
    _set(R.Base, BG_INPUT)
    _set(R.AlternateBase, BG_PANEL)
    _set(R.Text, TEXT_PRIMARY)
    _set(R.BrightText, ACCENT)
    _set(R.Button, BG_SURFACE)
    _set(R.ButtonText, TEXT_PRIMARY)
    _set(R.Highlight, ACCENT)
    _set(R.HighlightedText, TEXT_PRIMARY)
    _set(R.Link, ACCENT)
    _set(R.ToolTipBase, BG_SURFACE)
    _set(R.ToolTipText, TEXT_PRIMARY)

    # Inactive group
    _set(R.Window, BG_APP, G.Inactive)
    _set(R.WindowText, TEXT_SECONDARY, G.Inactive)
    _set(R.Base, BG_INPUT, G.Inactive)
    _set(R.Text, TEXT_SECONDARY, G.Inactive)
    _set(R.Button, BG_SURFACE, G.Inactive)
    _set(R.ButtonText, TEXT_SECONDARY, G.Inactive)

    # Disabled group
    _set(R.Window, BG_APP, G.Disabled)
    _set(R.WindowText, TEXT_DISABLED, G.Disabled)
    _set(R.Text, TEXT_DISABLED, G.Disabled)
    _set(R.Button, BG_PANEL, G.Disabled)
    _set(R.ButtonText, TEXT_DISABLED, G.Disabled)

    return p


# ---------------------------------------------------------------------------
# Global application QSS
# ---------------------------------------------------------------------------


def global_qss() -> str:
    return f"""
/* -------- Base -------- */
QWidget {{
    background-color: {BG_APP};
    color: {TEXT_PRIMARY};
    font-family: Inter, "Segoe UI", "Helvetica Neue", Arial;
    font-size: 12px;
}}

/* -------- Toolbar -------- */
QToolBar {{
    background-color: {BG_APP};
    border: none;
    border-bottom: 1px solid {BORDER_SUBTLE};
    spacing: {SPACING_MD}px;
    padding: {SPACING_SM}px {SPACING_MD}px;
    min-height: {TOOLBAR_HEIGHT}px;
}}
QToolBar::separator {{
    background-color: {BORDER_SUBTLE};
    width: 1px;
    margin: {SPACING_SM}px {SPACING_MD}px;
}}

/* -------- Buttons -------- */
QPushButton {{
    background-color: {BG_HOVER};
    border: 1px solid {BORDER_DEFAULT};
    border-radius: {RADIUS_SM}px;
    padding: 5px 14px;
    color: {TEXT_PRIMARY};
    font-size: 12px;
    min-height: {CONTROL_HEIGHT_SM}px;
}}
QPushButton:hover {{
    background-color: {BG_ACTIVE};
    border-color: {BORDER_DEFAULT};
}}
QPushButton:pressed {{
    background-color: {BG_PANEL};
}}
QPushButton:checked {{
    background-color: {ACCENT_MUTED};
    border-color: {ACCENT};
    color: {ACCENT};
}}
QPushButton:disabled {{
    background-color: {BG_PANEL};
    border-color: {BORDER_SUBTLE};
    color: {TEXT_DISABLED};
}}
QPushButton[accent="true"] {{
    background-color: {ACCENT};
    border-color: {ACCENT};
    color: {TEXT_ON_ACCENT};
    font-weight: 600;
}}
QPushButton[accent="true"]:hover {{
    background-color: {ACCENT_HOVER};
    border-color: {ACCENT_HOVER};
}}
QPushButton[flat="true"] {{
    background-color: transparent;
    border: none;
    padding: 4px 8px;
}}
QPushButton[flat="true"]:hover {{
    background-color: {BG_HOVER};
}}
QPushButton[toolbar="true"] {{
    background-color: transparent;
    border: 1px solid transparent;
    color: {TEXT_SECONDARY};
    padding: 4px 10px;
}}
QPushButton[toolbar="true"]:hover {{
    background-color: {BG_HOVER};
    border-color: {BORDER_SUBTLE};
    color: {TEXT_PRIMARY};
}}
QPushButton[toolbar="true"]:pressed {{
    background-color: {BG_ACTIVE};
}}
QPushButton[toolbar="true"]:disabled {{
    background-color: transparent;
    border-color: transparent;
    color: {TEXT_DISABLED};
}}
QPushButton[toolbar="true"][accent="true"] {{
    background-color: {ACCENT};
    border-color: {ACCENT};
    color: {TEXT_ON_ACCENT};
    font-weight: 600;
}}
QPushButton[toolbar="true"][accent="true"]:hover {{
    background-color: {ACCENT_HOVER};
    border-color: {ACCENT_HOVER};
    color: {TEXT_ON_ACCENT};
}}

/* -------- Icon-only toolbar buttons -------- */
QToolButton {{
    background-color: transparent;
    border: none;
    border-radius: {RADIUS_SM}px;
    padding: 6px;
    color: {TEXT_SECONDARY};
}}
QToolButton:hover {{
    background-color: {BG_HOVER};
    color: {TEXT_PRIMARY};
}}
QToolButton:pressed, QToolButton:checked {{
    background-color: {BG_ACTIVE};
    color: {ACCENT};
}}

/* -------- Input fields -------- */
QLineEdit, QTextEdit, QPlainTextEdit {{
    background-color: {BG_INPUT};
    border: 1px solid {BORDER_DEFAULT};
    border-radius: {RADIUS_SM}px;
    padding: 4px 8px;
    color: {TEXT_PRIMARY};
    selection-background-color: {ACCENT_MUTED};
    selection-color: {TEXT_PRIMARY};
    min-height: {CONTROL_HEIGHT_SM}px;
}}
QLineEdit:focus, QTextEdit:focus, QPlainTextEdit:focus {{
    border-color: {ACCENT};
}}
QLineEdit:disabled {{
    background-color: {BG_PANEL};
    color: {TEXT_DISABLED};
}}

/* -------- SpinBox -------- */
QSpinBox, QDoubleSpinBox {{
    background-color: {BG_INPUT};
    border: 1px solid {BORDER_DEFAULT};
    border-radius: {RADIUS_SM}px;
    padding: 3px 6px;
    color: {TEXT_PRIMARY};
    min-height: {CONTROL_HEIGHT_SM}px;
}}
QSpinBox:focus, QDoubleSpinBox:focus {{
    border-color: {ACCENT};
}}
QSpinBox::up-button, QDoubleSpinBox::up-button,
QSpinBox::down-button, QDoubleSpinBox::down-button {{
    background-color: {BG_HOVER};
    border: none;
    width: 16px;
}}
QSpinBox::up-button:hover, QDoubleSpinBox::up-button:hover,
QSpinBox::down-button:hover, QDoubleSpinBox::down-button:hover {{
    background-color: {BG_ACTIVE};
}}

/* -------- ComboBox -------- */
QComboBox {{
    background-color: {BG_INPUT};
    border: 1px solid {BORDER_DEFAULT};
    border-radius: {RADIUS_SM}px;
    padding: 4px 8px;
    color: {TEXT_PRIMARY};
    min-height: {CONTROL_HEIGHT_SM}px;
}}
QComboBox:focus {{
    border-color: {ACCENT};
}}
QComboBox:disabled {{
    background-color: {BG_PANEL};
    color: {TEXT_DISABLED};
}}
QComboBox::drop-down {{
    border: none;
    width: 20px;
}}
QComboBox::down-arrow {{
    width: 10px;
    height: 10px;
}}
QComboBox QAbstractItemView {{
    background-color: {BG_SURFACE};
    border: 1px solid {BORDER_DEFAULT};
    selection-background-color: {ACCENT_MUTED};
    selection-color: {TEXT_PRIMARY};
    outline: none;
    padding: 2px;
}}

/* -------- Checkboxes -------- */
QCheckBox {{
    spacing: {SPACING_MD}px;
    color: {TEXT_PRIMARY};
}}
QCheckBox::indicator {{
    width: 15px;
    height: 15px;
    border-radius: {RADIUS_SM}px;
    border: 1px solid {BORDER_DEFAULT};
    background-color: {BG_INPUT};
}}
QCheckBox::indicator:checked {{
    background-color: {ACCENT};
    border-color: {ACCENT};
    image: url({CHECKMARK_ICON});
}}
QCheckBox::indicator:indeterminate {{
    background-color: {ACCENT_MUTED};
    border-color: {ACCENT};
}}
QCheckBox:disabled {{
    color: {TEXT_DISABLED};
}}

/* -------- Sliders -------- */
QSlider::groove:horizontal {{
    height: 4px;
    background: {BG_HOVER};
    border-radius: 2px;
    margin: 0;
}}
QSlider::handle:horizontal {{
    background: {TEXT_SECONDARY};
    border: 2px solid {BG_APP};
    width: 14px;
    height: 14px;
    border-radius: 7px;
    margin: -5px 0;
}}
QSlider::handle:horizontal:hover {{
    background: {TEXT_PRIMARY};
}}
QSlider::sub-page:horizontal {{
    background: {ACCENT};
    border-radius: 2px;
}}

/* -------- ScrollBars -------- */
QScrollBar:vertical {{
    background: transparent;
    width: 6px;
    margin: 0;
}}
QScrollBar::handle:vertical {{
    background: {BORDER_DEFAULT};
    border-radius: 3px;
    min-height: 24px;
}}
QScrollBar::handle:vertical:hover {{
    background: {TEXT_MUTED};
}}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{
    height: 0;
}}
QScrollBar:horizontal {{
    background: transparent;
    height: 6px;
    margin: 0;
}}
QScrollBar::handle:horizontal {{
    background: {BORDER_DEFAULT};
    border-radius: 3px;
    min-width: 24px;
}}
QScrollBar::handle:horizontal:hover {{
    background: {TEXT_MUTED};
}}
QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal {{
    width: 0;
}}

/* -------- Splitter -------- */
QSplitter::handle {{
    background-color: {BORDER_SUBTLE};
}}
QSplitter::handle:horizontal {{
    width: 1px;
}}
QSplitter::handle:vertical {{
    height: 1px;
}}

/* -------- GroupBox → replaced by SectionCard but keep fallback -------- */
QGroupBox {{
    border: 1px solid {BORDER_SUBTLE};
    border-radius: {RADIUS_MD}px;
    margin-top: 18px;
    padding: {SPACING_MD}px {SPACING_SM}px {SPACING_SM}px {SPACING_SM}px;
    font-size: 10px;
    font-weight: 500;
    color: {TEXT_MUTED};
}}
QGroupBox::title {{
    subcontrol-origin: margin;
    subcontrol-position: top left;
    left: 10px;
    padding: 0 4px;
    color: {TEXT_MUTED};
    font-size: 10px;
    text-transform: uppercase;
    letter-spacing: 0.5px;
}}

/* -------- Labels -------- */
QLabel[role="section"] {{
    color: {TEXT_MUTED};
    font-size: 10px;
    font-weight: 500;
    text-transform: uppercase;
    letter-spacing: 0.5px;
}}
QLabel[role="value"] {{
    color: {TEXT_PRIMARY};
    font-size: 12px;
    font-weight: 600;
}}
QLabel[role="muted"] {{
    color: {TEXT_SECONDARY};
    font-size: 11px;
}}

/* -------- Progress bar -------- */
QProgressBar {{
    background-color: {BG_HOVER};
    border: none;
    border-radius: {RADIUS_SM}px;
    height: 4px;
    text-align: center;
    color: transparent;
}}
QProgressBar::chunk {{
    background-color: {ACCENT};
    border-radius: {RADIUS_SM}px;
}}

/* -------- Status bar -------- */
QStatusBar {{
    background-color: {BG_APP};
    border-top: 1px solid {BORDER_SUBTLE};
    color: {TEXT_SECONDARY};
    font-size: 11px;
    padding: 2px {SPACING_MD}px;
}}
QStatusBar::item {{
    border: none;
}}

/* -------- Scroll area -------- */
QScrollArea {{
    border: none;
    background-color: transparent;
}}
QScrollArea > QWidget > QWidget {{
    background-color: transparent;
}}

/* -------- Tab bar -------- */
QTabBar::tab {{
    background-color: transparent;
    border: none;
    border-bottom: 2px solid transparent;
    padding: 6px 14px;
    color: {TEXT_SECONDARY};
    font-size: 12px;
}}
QTabBar::tab:selected {{
    border-bottom-color: {ACCENT};
    color: {TEXT_PRIMARY};
    font-weight: 600;
}}
QTabBar::tab:hover {{
    color: {TEXT_PRIMARY};
}}
QTabWidget::pane {{
    border: none;
    border-top: 1px solid {BORDER_SUBTLE};
}}

/* -------- Tooltip -------- */
QToolTip {{
    background-color: {BG_SURFACE};
    border: 1px solid {BORDER_DEFAULT};
    border-radius: {RADIUS_SM}px;
    color: {TEXT_PRIMARY};
    padding: 4px 8px;
    font-size: 11px;
}}

/* -------- Dialog -------- */
QDialog {{
    background-color: {BG_PANEL};
}}

/* -------- Frame -------- */
QFrame[frameShape="4"],
QFrame[frameShape="5"] {{
    background-color: {BORDER_SUBTLE};
    border: none;
    max-height: 1px;
    min-height: 1px;
}}
"""


# ---------------------------------------------------------------------------
# Pyqtgraph styling — call once at app startup
# ---------------------------------------------------------------------------


def apply_pyqtgraph_theme() -> None:
    """Configure pyqtgraph's global defaults to match the design system."""
    try:
        import pyqtgraph as pg

        pg.setConfigOption("background", PLOT_BG)
        pg.setConfigOption("foreground", PLOT_AXIS_TEXT)
        pg.setConfigOption("antialias", True)
        pg.setConfigOption("useOpenGL", False)
    except ImportError:
        pass


# ---------------------------------------------------------------------------
# App-level entry point
# ---------------------------------------------------------------------------


def apply_theme(app: QApplication) -> None:
    """Apply the full design system to a QApplication instance."""
    app.setStyle("Fusion")
    app.setPalette(build_palette())
    app.setFont(font())
    app.setStyleSheet(global_qss())
    apply_pyqtgraph_theme()
