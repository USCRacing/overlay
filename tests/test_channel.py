import math
import unittest
import warnings

import numpy as np

from models.channel import Channel


class ChannelTest(unittest.TestCase):
    def test_time_array_is_cached_and_rebuilt_when_frequency_changes(self):
        channel = Channel("Speed", np.array([10.0, 20.0, 30.0]), "mph", 10)

        first = channel.get_time_array()
        second = channel.get_time_array()

        self.assertIs(first, second)
        np.testing.assert_allclose(first, np.array([0.0, 0.1, 0.2]))

        channel._frequency = 5
        rebuilt = channel.get_time_array()

        self.assertIsNot(rebuilt, first)
        np.testing.assert_allclose(rebuilt, np.array([0.0, 0.2, 0.4]))

    def test_empty_channel_returns_nan_without_index_error(self):
        channel = Channel("Empty", np.array([]), frequency=10)

        self.assertEqual(len(channel.get_time_array()), 0)
        self.assertTrue(math.isnan(channel.get_value_at_time(1.0)))
        self.assertTrue(math.isnan(channel.min_value))
        self.assertTrue(math.isnan(channel.max_value))

    def test_all_nan_min_max_do_not_warn_or_raise(self):
        channel = Channel("NaN", np.array([np.nan, np.nan]), frequency=1)

        with warnings.catch_warnings():
            warnings.simplefilter("error", RuntimeWarning)
            self.assertTrue(math.isnan(channel.min_value))
            self.assertTrue(math.isnan(channel.max_value))

        self.assertTrue(math.isnan(channel.get_value_at_time(0.5)))


if __name__ == "__main__":
    unittest.main()
