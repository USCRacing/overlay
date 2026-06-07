import os
import unittest
from unittest.mock import patch

import numpy as np

from models.channel import Channel
from models.telemetry_data import TelemetryData
from utils.derived_channel import FormulaError, evaluate_formula_samples

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")


class CountingChannel(Channel):
    def __init__(self, name, data, unit=None, frequency=None):
        super().__init__(name, data, unit, frequency)
        self.value_lookup_count = 0

    def get_value_at_time(self, time):
        self.value_lookup_count += 1
        return super().get_value_at_time(time)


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

    def test_vectorized_eval_interpolates_references_without_per_sample_lookup(self):
        telemetry = TelemetryData()
        telemetry.channels["Base"] = CountingChannel(
            "Base", np.array([0.0, 10.0, 20.0, 30.0]), frequency=1
        )
        telemetry.channels["Half Rate"] = CountingChannel(
            "Half Rate", np.array([100.0, 300.0]), frequency=0.5
        )

        values, frequency, references = evaluate_formula_samples(
            telemetry,
            'max(ch("Base"), ch("Half Rate") / 10)',
            "Base",
        )

        self.assertEqual(frequency, 1)
        self.assertEqual(references, ["Base", "Half Rate"])
        np.testing.assert_allclose(values, np.array([10.0, 20.0, 30.0, 30.0]))
        self.assertEqual(telemetry.channels["Base"].value_lookup_count, 0)
        self.assertEqual(telemetry.channels["Half Rate"].value_lookup_count, 0)

    def test_division_errors_become_nan_samples(self):
        values, _frequency, _references = evaluate_formula_samples(
            self.telemetry,
            'ch("GPS.Speed") / (ch("Lat G") - ch("Lat G"))',
            "GPS.Speed",
        )

        self.assertTrue(np.all(np.isnan(values)))

    def test_divide_by_zero_only_replaces_non_finite_samples(self):
        values, _frequency, _references = evaluate_formula_samples(
            self.telemetry,
            'ch("GPS.Speed") / (ch("GPS.Speed") - 2)',
            "GPS.Speed",
        )

        self.assertAlmostEqual(values[0], -1.0)
        self.assertTrue(np.isnan(values[1]))
        self.assertAlmostEqual(values[2], 3.0)

    def test_non_finite_output_becomes_nan(self):
        values, _frequency, _references = evaluate_formula_samples(
            self.telemetry,
            'exp(1000) * ch("GPS.Speed")',
            "GPS.Speed",
        )

        self.assertTrue(np.all(np.isnan(values)))


class DerivedChannelDialogTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from PyQt6.QtWidgets import QApplication

        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        self.telemetry = TelemetryData()
        self.telemetry.channels["GPS.Speed"] = Channel(
            "GPS.Speed", np.array([1.0, 2.0, 3.0]), "m/s", 1
        )

    def test_create_reuses_last_preview_result(self):
        from views.derived_channel_dialog import DerivedChannelDialog

        dialog = DerivedChannelDialog(self.telemetry)
        dialog.name_edit.setText("Speed Twice")
        dialog.unit_edit.setText("m/s")
        dialog.base_combo.setText("GPS.Speed")
        dialog.formula_edit.setPlainText('ch("GPS.Speed") * 2')

        with patch(
            "views.derived_channel_dialog.evaluate_formula_samples",
            return_value=(np.array([2.0, 4.0, 6.0]), 1, ["GPS.Speed"]),
        ) as evaluate:
            dialog._preview()
            dialog._create()

        self.assertEqual(evaluate.call_count, 1)
        self.assertIsNotNone(dialog.result_data)
        np.testing.assert_allclose(dialog.result_data["data"], np.array([2.0, 4.0, 6.0]))


if __name__ == "__main__":
    unittest.main()
