import struct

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


def test_unknown_channel_type_reports_raw_dtype_metadata(tmp_path):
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
        raw_dtype_a=0x0009,
        raw_dtype=0x0004,
    )

    with pytest.raises(ValueError, match=r"dtype_a=0x0009, dtype=0x0004"):
        _ = channel.data


def test_unsigned_32_bit_channel_type_reads_verified_integer_channels(tmp_path):
    data_path = tmp_path / "uint32.ld"
    meta_size = struct.calcsize(ldChan.fmt)
    values = np.array([0, 10, 316306481], dtype=np.uint32)
    metadata = struct.pack(
        ldChan.fmt,
        0,
        0,
        meta_size,
        len(values),
        0,
        0x0006,
        0x0004,
        10,
        0,
        1,
        1,
        0,
        b"GPS.Satellites",
        b"GPS",
        b"",
    )
    data_path.write_bytes(metadata + values.tobytes())

    channel = ldChan.fromfile(str(data_path), 0)

    assert channel.raw_dtype_a == 0x0006
    assert channel.raw_dtype == 0x0004
    assert channel.dtype == np.uint32
    np.testing.assert_allclose(channel.data, values.astype(float))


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

    with pytest.raises(ValueError, match="data is incomplete"):
        _ = channel.data
