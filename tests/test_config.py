import json
import tempfile
import unittest
from pathlib import Path

from config import Config


class ConfigTest(unittest.TestCase):
    def test_load_missing_file_sets_clear_error(self):
        config = Config()
        missing_path = Path(tempfile.gettempdir()) / "telemetry_overlay_missing_config.json"

        self.assertFalse(config.load(missing_path))
        self.assertIn("does not exist", config.load_error)
        self.assertIn(str(missing_path), config.load_error)

    def test_load_invalid_json_sets_clear_error(self):
        config = Config()
        with tempfile.TemporaryDirectory() as tmp_dir:
            path = Path(tmp_dir) / "config.json"
            path.write_text("{bad json", encoding="utf-8")

            self.assertFalse(config.load(path))

        self.assertIn("not valid JSON", config.load_error)

    def test_load_valid_config_clears_error(self):
        config = Config()
        with tempfile.TemporaryDirectory() as tmp_dir:
            path = Path(tmp_dir) / "config.json"
            path.write_text(json.dumps({"settings": {"WINDOW_MIN_WIDTH": 1200}}), encoding="utf-8")

            self.assertTrue(config.load(path))

        self.assertEqual(config.load_error, "")
        self.assertEqual(config.get("WINDOW_MIN_WIDTH"), 1200)


if __name__ == "__main__":
    unittest.main()
