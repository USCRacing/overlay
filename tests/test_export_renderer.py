import unittest

from controllers.export_renderer import (
    _calculate_total_frames,
    _emit_progress,
    _quality_video_settings,
)


class ExportRendererHelperTest(unittest.TestCase):
    def test_1080p_quality_uses_aspect_preserving_scale_and_pad(self):
        width, height, scale_filter = _quality_video_settings("1080p", 1440, 1080)

        self.assertEqual(width, 1920)
        self.assertEqual(height, 1080)
        self.assertIn("force_original_aspect_ratio=decrease", scale_filter)
        self.assertIn("pad=1920:1080:(ow-iw)/2:(oh-ih)/2", scale_filter)

    def test_source_quality_keeps_source_dimensions_without_filter(self):
        width, height, scale_filter = _quality_video_settings("source", 1080, 1920)

        self.assertEqual(width, 1080)
        self.assertEqual(height, 1920)
        self.assertIsNone(scale_filter)

    def test_total_frames_uses_ceil_without_extra_float_noise_frame(self):
        self.assertEqual(_calculate_total_frames(1.0, 30.0), 30)
        self.assertEqual(_calculate_total_frames(1.0 + 1e-12, 30.0), 30)
        self.assertEqual(_calculate_total_frames(1.01, 30.0), 31)
        self.assertEqual(_calculate_total_frames(0.001, 30.0), 1)

    def test_progress_reports_hundred_percent_when_expected_frames_emitted(self):
        calls = []

        _emit_progress(lambda done, total: calls.append((done, total)), 30, 30)

        self.assertEqual(calls, [(30, 30)])

    def test_progress_can_complete_from_actual_emitted_frame_total(self):
        calls = []

        _emit_progress(lambda done, total: calls.append((done, total)), 29, 29)

        self.assertEqual(calls, [(29, 29)])


if __name__ == "__main__":
    unittest.main()
