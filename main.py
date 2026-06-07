import argparse
import sys

from PyQt6.QtWidgets import QApplication, QMessageBox

from config import Config
from utils.theme import apply_theme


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

    apply_theme(app)

    config = Config()
    if args.config:
        if not config.load(args.config):
            message = config.load_error or f"Failed to load configuration: {args.config}"
            print(f"Warning: {message}", file=sys.stderr)
            QMessageBox.warning(None, "Configuration", message)

    from views.main_window import MainWindow

    window = MainWindow(config)
    window.setMinimumSize(config.WINDOW_MIN_WIDTH, config.WINDOW_MIN_HEIGHT)

    if args.ld_file:
        window.load_ld_file(args.ld_file)
    if args.video_file:
        window.load_video_file(args.video_file)

    window.showMaximized()

    sys.exit(app.exec())


if __name__ == "__main__":
    main()
