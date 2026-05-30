import unittest

import numpy as np

from models.channel import Channel
from models.telemetry_data import TelemetryData
from utils.derived_channel import FormulaError, evaluate_formula_samples


class DerivedChannelFormulaTest(unittest.TestCase):
    def setUp(self):
        self.telemetry = TelemetryData()
        self.telemetry.channels["GPS.Speed"] = Channel(
            "GPS.Speed", np.array([1.0, 2.0, 3.0]), "m/s", 1
        )
        self.telemetry.channels["Lat G"] = Channel(
            "Lat G", np.array([0.0, 0.5, 1.0, 1.5, 2.0]), "g", 2
        )

    def test_exact_channel_names_and_safe_math(self):
        values, frequency, references = evaluate_formula_samples(
            self.telemetry,
            'sqrt(ch("GPS.Speed")**2) + ch("Lat G")',
            "GPS.Speed",
        )

        self.assertEqual(frequency, 1)
        self.assertEqual(references, ["GPS.Speed", "Lat G"])
        np.testing.assert_allclose(values, np.array([1.0, 3.0, 5.0]))

    def test_unknown_channel_is_rejected(self):
        with self.assertRaises(FormulaError):
            evaluate_formula_samples(self.telemetry, 'ch("Missing") + 1', "GPS.Speed")

    def test_unsafe_expression_is_rejected(self):
        with self.assertRaises(FormulaError):
            evaluate_formula_samples(self.telemetry, '__import__("os")', "GPS.Speed")

    def test_division_errors_become_nan_samples(self):
        values, _frequency, _references = evaluate_formula_samples(
            self.telemetry,
            'ch("GPS.Speed") / (ch("Lat G") - ch("Lat G"))',
            "GPS.Speed",
        )

        self.assertTrue(np.all(np.isnan(values)))


if __name__ == "__main__":
    unittest.main()
