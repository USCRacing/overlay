import numpy as np
import pytest

from models.channel import Channel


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


@pytest.mark.xfail(reason="Empty-channel handling is tracked in PROJECT_CODE_REVIEW_REPORT §8")
def test_empty_channel_has_clear_value_error_instead_of_index_error():
    channel = Channel("Empty", np.array([]), None, 1)

    with pytest.raises(ValueError, match="empty"):
        channel.get_value_at_time(0.0)
