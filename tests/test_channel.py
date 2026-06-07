import math
import warnings

import numpy as np
import pytest

from models.channel import Channel


def test_time_array_is_cached_and_rebuilt_when_frequency_changes():
    channel = Channel("Speed", np.array([10.0, 20.0, 30.0]), "mph", 10)

    first = channel.get_time_array()
    second = channel.get_time_array()

    assert first is second
    np.testing.assert_allclose(first, np.array([0.0, 0.1, 0.2]))

    channel._frequency = 5
    rebuilt = channel.get_time_array()

    assert rebuilt is not first
    np.testing.assert_allclose(rebuilt, np.array([0.0, 0.2, 0.4]))


def test_empty_channel_returns_nan_without_index_error():
    channel = Channel("Empty", np.array([]), frequency=10)

    assert len(channel.get_time_array()) == 0
    assert math.isnan(channel.get_value_at_time(1.0))
    assert math.isnan(channel.min_value)
    assert math.isnan(channel.max_value)


def test_all_nan_min_max_do_not_warn_or_raise():
    channel = Channel("NaN", np.array([np.nan, np.nan]), frequency=1)

    with warnings.catch_warnings():
        warnings.simplefilter("error", RuntimeWarning)
        assert math.isnan(channel.min_value)
        assert math.isnan(channel.max_value)

    assert math.isnan(channel.get_value_at_time(0.5))


def test_get_value_at_time_interpolates_and_clamps_to_edges():
    channel = Channel("Speed", np.array([10.0, 20.0, 40.0]), "km/h", 2)

    assert channel.get_value_at_time(-1.0) == pytest.approx(10.0)
    assert channel.get_value_at_time(0.25) == pytest.approx(15.0)
    assert channel.get_value_at_time(0.75) == pytest.approx(30.0)
    assert channel.get_value_at_time(2.0) == pytest.approx(40.0)


def test_get_value_at_time_single_sample_is_stable():
    channel = Channel("RPM", np.array([7200.0]), "rpm", 50)

    assert channel.get_value_at_time(-10.0) == pytest.approx(7200.0)
    assert channel.get_value_at_time(0.0) == pytest.approx(7200.0)
    assert channel.get_value_at_time(10.0) == pytest.approx(7200.0)


def test_get_time_array_requires_positive_frequency():
    channel = Channel("Brake", np.array([0.0, 1.0]), "%", 0)

    with pytest.raises(ValueError, match="Frequency must be positive"):
        channel.get_time_array()
