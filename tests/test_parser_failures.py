import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import numpy as np

from models.telemetry_data import TelemetryData
from parsers.ldparser import ldChan


class LdChannelDataFailureTest(unittest.TestCase):
    def test_incomplete_channel_read_raises_without_caching_partial_data(self):
        with tempfile.TemporaryDirectory() as tmp_dir:
            data_path = Path(tmp_dir) / "truncated.ld"
            np.array([1.0, 2.0], dtype=np.float32).tofile(data_path)

            chan = ldChan(
                str(data_path),
                0,
                0,
                0,
                0,
                4,
                np.float32,
                10,
                0,
                1,
                1,
                0,
                "RPM",
                "RPM",
                "rpm",
            )

            with self.assertRaisesRegex(ValueError, "incomplete"):
                _ = chan.data

            self.assertIsNone(chan._data)

            with self.assertRaisesRegex(ValueError, "incomplete"):
                _ = chan.data


class TelemetryDataParserFailureTest(unittest.TestCase):
    def test_load_from_ld_skips_bad_channel_without_partial_data(self):
        good_channel = FakeChannel("Speed", np.array([10.0, 20.0]), "km/h", 2)
        bad_channel = FakeBadChannel("RPM", "Channel RPM data is incomplete")

        with patch("parsers.ldparser.ldData.fromfile") as fromfile:
            fromfile.return_value = FakeLdData([good_channel, bad_channel])

            telemetry = TelemetryData()
            telemetry.load_from_ld("fake.ld")

        self.assertEqual(telemetry.get_channel_names(), ["Speed"])
        np.testing.assert_allclose(telemetry.get_channel("Speed").data, np.array([10.0, 20.0]))
        self.assertEqual(
            telemetry.skipped_channels,
            [("RPM", "Channel RPM data is incomplete")],
        )

    def test_load_from_ld_rejects_files_with_no_readable_channels(self):
        bad_channel = FakeBadChannel("RPM", "Channel RPM data is incomplete")

        with patch("parsers.ldparser.ldData.fromfile") as fromfile:
            fromfile.return_value = FakeLdData([bad_channel])

            telemetry = TelemetryData()
            with self.assertRaisesRegex(ValueError, "No readable telemetry channels"):
                telemetry.load_from_ld("fake.ld")

        self.assertEqual(
            telemetry.skipped_channels,
            [("RPM", "Channel RPM data is incomplete")],
        )


class MainWindowParseFailureTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

        from PyQt6.QtWidgets import QApplication

        cls.app = QApplication.instance() or QApplication([])

    def test_parse_data_failure_warns_and_resets_to_no_data_state(self):
        from views.main_window import MainWindow

        window = MainWindow()
        window._ld_path = "/tmp/truncated.ld"
        try:
            with (
                patch(
                    "models.telemetry_data.TelemetryData.load_from_ld",
                    side_effect=ValueError("Not all data read"),
                ),
                patch("views.main_window.QMessageBox.warning") as warning,
            ):
                window.parse_data()

            self.assertIsNone(window._telemetry_data)
            self.assertEqual(window._channel_map, {})
            self.assertEqual(window._all_channel_names, [])
            self.assertFalse(window._math_channel_button.isEnabled())
            warning.assert_called_once()
            self.assertIn("Could not parse", warning.call_args.args[2])
            self.assertIn("truncated.ld", warning.call_args.args[2])
        finally:
            window.close()
            window.deleteLater()


class FakeLdData:
    def __init__(self, channs):
        self.head = FakeHead()
        self.channs = channs


class FakeHead:
    driver = "Driver"
    vehicleid = "Vehicle"
    venue = "Venue"
    datetime = None
    short_comment = None
    event = None


class FakeChannel:
    def __init__(self, name, data, unit, freq):
        self.name = name
        self._data = data
        self.unit = unit
        self.freq = freq

    @property
    def data(self):
        return self._data


class FakeBadChannel:
    def __init__(self, name, message):
        self.name = name
        self.message = message
        self.freq = 1
        self.unit = None

    @property
    def data(self):
        raise ValueError(self.message)


if __name__ == "__main__":
    unittest.main()
