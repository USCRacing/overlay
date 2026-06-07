import numpy as np
import pytest

from parsers.ldparser import decode_string, ldChan


def test_decode_string_handles_empty_utf8_and_latin1_bytes():
    assert decode_string(b"") == ""
    assert decode_string("Speed \u2605".encode("utf-8") + b"\0ignored") == "Speed \u2605"
    assert decode_string(b"Temp \xb0C\0ignored") == "Temp \u00b0C"


def test_unknown_channel_type_raises_before_reading_data(tmp_path):
    data_path = tmp_path / "sample.ld"
    data_path.write_bytes(b"")
    channel = ldChan(
        str(data_path),
        meta_ptr=0,
        prev_meta_ptr=0,
        next_meta_ptr=0,
        data_ptr=0,
        data_len=1,
        dtype=None,
        freq=1,
        shift=0,
        mul=1,
        scale=1,
        dec=0,
        name="Unknown",
        short_name="UNK",
        unit="",
    )

    with pytest.raises(ValueError, match="unknown data type"):
        _ = channel.data


@pytest.mark.xfail(reason="Truncated LD channel handling is a separate P0 report todo")
def test_truncated_channel_data_raises_instead_of_returning_partial_data(tmp_path):
    data_path = tmp_path / "truncated.ld"
    data_path.write_bytes(np.array([123], dtype=np.int16).tobytes())
    channel = ldChan(
        str(data_path),
        meta_ptr=0,
        prev_meta_ptr=0,
        next_meta_ptr=0,
        data_ptr=0,
        data_len=2,
        dtype=np.int16,
        freq=1,
        shift=0,
        mul=1,
        scale=1,
        dec=0,
        name="Short",
        short_name="S",
        unit="",
    )

    with pytest.raises(ValueError, match="Not all data read"):
        _ = channel.data
