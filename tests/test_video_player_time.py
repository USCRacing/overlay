import math
import os
import unittest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from views.video_player import VideoPlayer


class VideoPlayerTimeTest(unittest.TestCase):
    def test_format_time_uses_minutes_below_one_hour(self):
        self.assertEqual(VideoPlayer._format_time(59.4), "00:59")

    def test_format_time_rounds_seconds_and_carries(self):
        self.assertEqual(VideoPlayer._format_time(59.9), "01:00")

    def test_format_time_uses_hours_for_long_clips(self):
        self.assertEqual(VideoPlayer._format_time(75 * 60), "1:15:00")

    def test_format_time_clamps_invalid_values(self):
        self.assertEqual(VideoPlayer._format_time(-1), "00:00")
        self.assertEqual(VideoPlayer._format_time(math.nan), "00:00")


if __name__ == "__main__":
    unittest.main()
