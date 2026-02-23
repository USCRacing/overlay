import argparse
import sys

from PyQt6.QtWidgets import QApplication

from config import Config


def apply_dark_style(app):
    app.setStyle("Fusion")
    dark_palette = app.palette()
    from PyQt6.QtGui import QColor
    from PyQt6.QtCore import Qt

    dark_palette.setColor(
        dark_palette.ColorGroup.Active, dark_palette.ColorRole.Window, QColor("#1a1a1a")
    )
    dark_palette.setColor(
        dark_palette.ColorGroup.Active,
        dark_palette.ColorRole.WindowText,
        QColor("#ffffff"),
    )
    dark_palette.setColor(
        dark_palette.ColorGroup.Active, dark_palette.ColorRole.Base, QColor("#2d2d2d")
    )
    dark_palette.setColor(
        dark_palette.ColorGroup.Active,
        dark_palette.ColorRole.AlternateBase,
        QColor("#3d3d3d"),
    )
    dark_palette.setColor(
        dark_palette.ColorGroup.Active,
        dark_palette.ColorRole.ToolTipBase,
        QColor("#ffffff"),
    )
    dark_palette.setColor(
        dark_palette.ColorGroup.Active,
        dark_palette.ColorRole.ToolTipText,
        QColor("#ffffff"),
    )
    dark_palette.setColor(
        dark_palette.ColorGroup.Active, dark_palette.ColorRole.Text, QColor("#ffffff")
    )
    dark_palette.setColor(
        dark_palette.ColorGroup.Active, dark_palette.ColorRole.Button, QColor("#3d3d3d")
    )
    dark_palette.setColor(
        dark_palette.ColorGroup.Active,
        dark_palette.ColorRole.ButtonText,
        QColor("#ffffff"),
    )
    dark_palette.setColor(
        dark_palette.ColorGroup.Active,
        dark_palette.ColorRole.BrightText,
        QColor("#ff6b35"),
    )
    dark_palette.setColor(
        dark_palette.ColorGroup.Active, dark_palette.ColorRole.Link, QColor("#ff6b35")
    )
    dark_palette.setColor(
        dark_palette.ColorGroup.Active,
        dark_palette.ColorRole.Highlight,
        QColor("#ff6b35"),
    )
    dark_palette.setColor(
        dark_palette.ColorGroup.Active,
        dark_palette.ColorRole.HighlightedText,
        QColor("#ffffff"),
    )

    dark_palette.setColor(
        dark_palette.ColorGroup.Inactive,
        dark_palette.ColorRole.Window,
        QColor("#1a1a1a"),
    )
    dark_palette.setColor(
        dark_palette.ColorGroup.Inactive,
        dark_palette.ColorRole.WindowText,
        QColor("#aaaaaa"),
    )
    dark_palette.setColor(
        dark_palette.ColorGroup.Inactive, dark_palette.ColorRole.Base, QColor("#2d2d2d")
    )
    dark_palette.setColor(
        dark_palette.ColorGroup.Inactive, dark_palette.ColorRole.Text, QColor("#aaaaaa")
    )
    dark_palette.setColor(
        dark_palette.ColorGroup.Inactive,
        dark_palette.ColorRole.Button,
        QColor("#3d3d3d"),
    )
    dark_palette.setColor(
        dark_palette.ColorGroup.Inactive,
        dark_palette.ColorRole.ButtonText,
        QColor("#aaaaaa"),
    )

    dark_palette.setColor(
        dark_palette.ColorGroup.Disabled,
        dark_palette.ColorRole.Window,
        QColor("#1a1a1a"),
    )
    dark_palette.setColor(
        dark_palette.ColorGroup.Disabled,
        dark_palette.ColorRole.WindowText,
        QColor("#555555"),
    )
    dark_palette.setColor(
        dark_palette.ColorGroup.Disabled, dark_palette.ColorRole.Text, QColor("#555555")
    )
    dark_palette.setColor(
        dark_palette.ColorGroup.Disabled,
        dark_palette.ColorRole.Button,
        QColor("#2d2d2d"),
    )
    dark_palette.setColor(
        dark_palette.ColorGroup.Disabled,
        dark_palette.ColorRole.ButtonText,
        QColor("#555555"),
    )

    app.setPalette(dark_palette)


def parse_arguments():
    parser = argparse.ArgumentParser(description="Telemetry Overlay Application")
    parser.add_argument("--ld-file", type=str, help="Path to LD file to load")
    parser.add_argument("--video-file", type=str, help="Path to video file to load")
    parser.add_argument("--config", type=str, help="Path to configuration file")
    return parser.parse_args()


def main():
    args = parse_arguments()

    app = QApplication(sys.argv)
    app.setApplicationName("Telemetry Overlay")
    app.setApplicationVersion("1.0.0")
    app.setOrganizationName("USC Racing")

    apply_dark_style(app)

    config = Config()
    if args.config:
        config.load(args.config)

    from views.main_window import MainWindow

    window = MainWindow(config)
    window.setMinimumSize(config.WINDOW_MIN_WIDTH, config.WINDOW_MIN_HEIGHT)

    if args.ld_file:
        window.load_ld_file(args.ld_file)
    if args.video_file:
        window.load_video_file(args.video_file)

    window.show()

    sys.exit(app.exec())


if __name__ == "__main__":
    main()
