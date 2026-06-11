import sys
import unittest
from types import SimpleNamespace
from unittest.mock import patch

import numpy as np

from models.telemetry_data import TelemetryData


class _FakeLdChannel:
    def __init__(self, name, data, freq, unit=None):
        self.name = name
        self._data = np.array(data)
        self.freq = freq
        self.unit = unit

    @property
    def data(self):
        return self._data


class _FakeLdData:
    parsed = None

    @classmethod
    def fromfile(cls, filepath):
        return cls.parsed


class TelemetryDataLoadTest(unittest.TestCase):
    def test_duration_uses_longest_parsed_channel(self):
        _FakeLdData.parsed = SimpleNamespace(
            head=SimpleNamespace(),
            channs=[
                _FakeLdChannel("Short", [1, 2, 3, 4, 5], 10),  # 0.5 s
                _FakeLdChannel("Long", [1, 2, 3, 4], 1),  # 4.0 s
                _FakeLdChannel("Fast", list(range(100)), 100),  # 1.0 s
            ],
        )
        telemetry = TelemetryData()

        with patch("models.telemetry_data.ldData", _FakeLdData):
            telemetry.load_from_ld("fake.ld")

        self.assertAlmostEqual(telemetry.duration, 4.0)

    def test_load_from_ld_does_not_mutate_sys_path(self):
        _FakeLdData.parsed = SimpleNamespace(
            head=SimpleNamespace(),
            channs=[_FakeLdChannel("Speed", [1, 2, 3], 1)],
        )
        before = list(sys.path)
        telemetry = TelemetryData()

        with patch("models.telemetry_data.ldData", _FakeLdData):
            telemetry.load_from_ld("fake.ld")

        self.assertEqual(sys.path, before)

    def test_get_values_at_time_can_limit_channel_names(self):
        telemetry = TelemetryData()
        telemetry.add_derived_channel("Speed", [0.0, 10.0, 20.0], frequency=1.0)
        telemetry.add_derived_channel("RPM", [1000.0, 2000.0, 3000.0], frequency=1.0)

        values = telemetry.get_values_at_time(1.5, channel_names={"Speed"})

        self.assertEqual(set(values), {"Speed"})
        self.assertAlmostEqual(values["Speed"], 15.0)


if __name__ == "__main__":
    unittest.main()
