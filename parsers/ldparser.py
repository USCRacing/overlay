"""Parser for MoTec ld files

Code created through reverse engineering the data format.
"""

import datetime
import struct

import numpy as np

GPS_CHANNEL_NAMES = {
    "latitude": ["GPS Latitude", "Gps Lat", "Latitude", "GPS_Latitude", "GPS_Lat"],
    "longitude": [
        "GPS Longitude",
        "Gps Long",
        "Longitude",
        "GPS_Longitude",
        "GPS_Long",
    ],
    "speed": ["GPS Speed", "Gps Speed", "Speed GPS", "GPS_Speed"],
}


class ldData(object):
    """Container for parsed data of an ld file.

    Allows reading and writing.
    """

    def __init__(self, head, channs):
        self.head = head
        self.channs = channs
        self._time_channel = None
        self._gps_lat_channel = None
        self._gps_lon_channel = None

    def __getitem__(self, item):
        if not isinstance(item, int):
            col = [n for n, x in enumerate(self.channs) if x.name == item]
            if len(col) != 1:
                raise Exception("Could get column", item, col)
            item = col[0]
        return self.channs[item]

    def __iter__(self):
        return iter([x.name for x in self.channs])

    def _find_channel_by_names(self, name_list):
        for name in name_list:
            for chan in self.channs:
                if chan.name.lower() == name.lower():
                    return chan
        return None

    @property
    def has_gps(self):
        return (
            self._find_channel_by_names(GPS_CHANNEL_NAMES["latitude"]) is not None
            and self._find_channel_by_names(GPS_CHANNEL_NAMES["longitude"]) is not None
        )

    @property
    def gps_latitude(self):
        if self._gps_lat_channel is None:
            self._gps_lat_channel = self._find_channel_by_names(GPS_CHANNEL_NAMES["latitude"])
        if self._gps_lat_channel is not None:
            return self._gps_lat_channel.data
        return None

    @property
    def gps_longitude(self):
        if self._gps_lon_channel is None:
            self._gps_lon_channel = self._find_channel_by_names(GPS_CHANNEL_NAMES["longitude"])
        if self._gps_lon_channel is not None:
            return self._gps_lon_channel.data
        return None

    def get_gps_data(self):
        if not self.has_gps:
            return None, None
        return self.gps_latitude, self.gps_longitude

    def get_channel_at_time(self, channel_name, time):
        channel = None
        for chan in self.channs:
            if chan.name == channel_name:
                channel = chan
                break
        if channel is None:
            raise ValueError(f"Channel '{channel_name}' not found")

        time_chan = None
        for chan in self.channs:
            if chan.name.lower() in ["time", "elapsed", "elapsed time"]:
                time_chan = chan
                break

        if time_chan is None:
            idx = int(time * channel.freq)
            if idx < 0:
                return channel.data[0]
            if idx >= len(channel.data):
                return channel.data[-1]
            return channel.data[idx]

        time_data = time_chan.data
        chan_data = channel.data

        if len(time_data) != len(chan_data):
            if len(time_data) < len(chan_data):
                time_data = np.interp(
                    np.linspace(0, 1, len(chan_data)),
                    np.linspace(0, 1, len(time_data)),
                    time_data,
                )
            else:
                chan_data = np.interp(
                    np.linspace(0, 1, len(time_data)),
                    np.linspace(0, 1, len(chan_data)),
                    chan_data,
                )

        return np.interp(time, time_data, chan_data)

    @classmethod
    def frompd(cls, df):
        freq, dtype = 10, np.float32
        meta_ptr = struct.calcsize(ldHead.fmt) + struct.calcsize(ldEvent.fmt)
        cols = [c for c in df.columns if np.issubdtype(df[c].dtype, np.number)]
        chanheadsize = struct.calcsize(ldChan.fmt)
        data_ptr = meta_ptr + len(cols) * chanheadsize
        event_ptr = struct.calcsize(ldHead.fmt)
        event = ldEvent("testevent", "0", "testcomment", 0, None)
        head = ldHead(
            meta_ptr,
            data_ptr,
            event_ptr,
            event,
            "testdriver",
            "testvehicleid",
            "testvenue",
            datetime.datetime.now(),
            "just a test",
        )
        channs, prev, next = [], 0, meta_ptr + chanheadsize
        for n, col in enumerate(cols):
            chan = ldChan(
                None,
                meta_ptr,
                prev,
                next if n < len(cols) - 1 else 0,
                data_ptr,
                len(df[col]),
                dtype,
                freq,
                0,
                1,
                1,
                0,
                col,
                col,
                "m",
            )
            chan._data = df[col].to_numpy(dtype)
            prev = meta_ptr
            meta_ptr = next
            next += chanheadsize
            data_ptr += chan._data.nbytes
            channs.append(chan)
        return cls(head, channs)

    @classmethod
    def fromfile(cls, f):
        return cls(*read_ldfile(f))

    def write(self, f):
        def conv_data(c):
            return ((c.data / c.mul) - c.shift) * c.scale / pow(10.0, -c.dec)

        with open(f, "wb") as f_:
            self.head.write(f_, len(self.channs))
            f_.seek(self.channs[0].meta_ptr)
            list(map(lambda c: c[1].write(f_, c[0]), enumerate(self.channs)))
            list(map(lambda c: f_.write(conv_data(c).astype(c.dtype)), self.channs))


class ldEvent(object):
    fmt = "<64s64s1024sH"

    def __init__(self, name, session, comment, venue_ptr, venue):
        self.name, self.session, self.comment, self.venue_ptr, self.venue = (
            name,
            session,
            comment,
            venue_ptr,
            venue,
        )

    @classmethod
    def fromfile(cls, f):
        name, session, comment, venue_ptr = struct.unpack(
            ldEvent.fmt, f.read(struct.calcsize(ldEvent.fmt))
        )
        name, session, comment = map(decode_string, [name, session, comment])
        venue = None
        if venue_ptr > 0:
            f.seek(venue_ptr)
            venue = ldVenue.fromfile(f)
        return cls(name, session, comment, venue_ptr, venue)

    def write(self, f):
        f.write(
            struct.pack(
                ldEvent.fmt,
                self.name.encode(),
                self.session.encode(),
                self.comment.encode(),
                self.venue_ptr,
            )
        )
        if self.venue_ptr > 0:
            f.seek(self.venue_ptr)
            self.venue.write(f)

    def __str__(self):
        return "%s; venue: %s" % (self.name, self.venue)


class ldVenue(object):
    fmt = "<64s1034xH"

    def __init__(self, name, vehicle_ptr, vehicle):
        self.name, self.vehicle_ptr, self.vehicle = name, vehicle_ptr, vehicle

    @classmethod
    def fromfile(cls, f):
        name, vehicle_ptr = struct.unpack(ldVenue.fmt, f.read(struct.calcsize(ldVenue.fmt)))
        vehicle = None
        if vehicle_ptr > 0:
            f.seek(vehicle_ptr)
            vehicle = ldVehicle.fromfile(f)
        return cls(decode_string(name), vehicle_ptr, vehicle)

    def write(self, f):
        f.write(struct.pack(ldVenue.fmt, self.name.encode(), self.vehicle_ptr))
        if self.vehicle_ptr > 0:
            f.seek(self.vehicle_ptr)
            self.vehicle.write(f)

    def __str__(self):
        return "%s; vehicle: %s" % (self.name, self.vehicle)


class ldVehicle(object):
    fmt = "<64s128xI32s32s"

    def __init__(self, id, weight, type, comment):
        self.id, self.weight, self.type, self.comment = id, weight, type, comment

    @classmethod
    def fromfile(cls, f):
        id, weight, type, comment = struct.unpack(
            ldVehicle.fmt, f.read(struct.calcsize(ldVehicle.fmt))
        )
        id, type, comment = map(decode_string, [id, type, comment])
        return cls(id, weight, type, comment)

    def write(self, f):
        f.write(
            struct.pack(
                ldVehicle.fmt,
                self.id.encode(),
                self.weight,
                self.type.encode(),
                self.comment.encode(),
            )
        )

    def __str__(self):
        return "%s (type: %s, weight: %i, %s)" % (
            self.id,
            self.type,
            self.weight,
            self.comment,
        )


class ldHead(object):
    fmt = "<" + ("I4xII20xI24xHHHI8sHHI4x16s16x16s16x64s64s64x64s64x1024xI66x64s126x")

    def __init__(
        self,
        meta_ptr,
        data_ptr,
        event_ptr,
        event,
        driver,
        vehicleid,
        venue,
        datetime,
        short_comment,
    ):
        (
            self.meta_ptr,
            self.data_ptr,
            self.event_ptr,
            self.event,
            self.driver,
            self.vehicleid,
            self.venue,
            self.datetime,
            self.short_comment,
        ) = (
            meta_ptr,
            data_ptr,
            event_ptr,
            event,
            driver,
            vehicleid,
            venue,
            datetime,
            short_comment,
        )

    @classmethod
    def fromfile(cls, f):
        (
            _,
            meta_ptr,
            data_ptr,
            event_ptr,
            _,
            _,
            _,
            _,
            _,
            _,
            _,
            n,
            date,
            time,
            driver,
            vehicleid,
            venue,
            _,
            short_comment,
        ) = struct.unpack(ldHead.fmt, f.read(struct.calcsize(ldHead.fmt)))
        date, time, driver, vehicleid, venue, short_comment = map(
            decode_string, [date, time, driver, vehicleid, venue, short_comment]
        )
        try:
            _datetime = datetime.datetime.strptime("%s %s" % (date, time), "%d/%m/%Y %H:%M:%S")
        except ValueError:
            _datetime = datetime.datetime.strptime("%s %s" % (date, time), "%d/%m/%Y %H:%M")
        event = None
        if event_ptr > 0:
            f.seek(event_ptr)
            event = ldEvent.fromfile(f)
        return cls(
            meta_ptr,
            data_ptr,
            event_ptr,
            event,
            driver,
            vehicleid,
            venue,
            _datetime,
            short_comment,
        )

    def write(self, f, n):
        f.write(
            struct.pack(
                ldHead.fmt,
                0x40,
                self.meta_ptr,
                self.data_ptr,
                self.event_ptr,
                1,
                0x4240,
                0xF,
                0x1F44,
                "ADL".encode(),
                420,
                0xADB0,
                n,
                self.datetime.date().strftime("%d/%m/%Y").encode(),
                self.datetime.time().strftime("%H:%M:%S").encode(),
                self.driver.encode(),
                self.vehicleid.encode(),
                self.venue.encode(),
                0xC81A4,
                self.short_comment.encode(),
            )
        )
        if self.event_ptr > 0:
            f.seek(self.event_ptr)
            self.event.write(f)

    def __str__(self):
        return (
            "driver:    %s\n"
            "vehicleid: %s\n"
            "venue:     %s\n"
            "event:     %s\n"
            "session:   %s\n"
            "short_comment: %s"
            % (
                self.driver,
                self.vehicleid,
                self.venue,
                self.event.name,
                self.event.session,
                self.short_comment,
            )
        )


class ldChan(object):
    """Channel (meta) data

    Parses and stores the channel meta data of a channel in a ld file.
    Needs the pointer to the channel meta block in the ld file.
    The actual data is read on demand using the 'data' property.
    """

    fmt = "<" + ("IIIIHHHHhhhh32s8s12s40x")

    def __init__(
        self,
        _f,
        meta_ptr,
        prev_meta_ptr,
        next_meta_ptr,
        data_ptr,
        data_len,
        dtype,
        freq,
        shift,
        mul,
        scale,
        dec,
        name,
        short_name,
        unit,
        raw_dtype_a=None,
        raw_dtype=None,
    ):
        self._f = _f
        self.meta_ptr = meta_ptr
        self._data = None
        self.raw_dtype_a = raw_dtype_a
        self.raw_dtype = raw_dtype
        (
            self.prev_meta_ptr,
            self.next_meta_ptr,
            self.data_ptr,
            self.data_len,
            self.dtype,
            self.freq,
            self.shift,
            self.mul,
            self.scale,
            self.dec,
            self.name,
            self.short_name,
            self.unit,
        ) = (
            prev_meta_ptr,
            next_meta_ptr,
            data_ptr,
            data_len,
            dtype,
            freq,
            shift,
            mul,
            scale,
            dec,
            name,
            short_name,
            unit,
        )

    @classmethod
    def fromfile(cls, _f, meta_ptr):
        with open(_f, "rb") as f:
            f.seek(meta_ptr)
            (
                prev_meta_ptr,
                next_meta_ptr,
                data_ptr,
                data_len,
                _,
                dtype_a,
                dtype,
                freq,
                shift,
                mul,
                scale,
                dec,
                name,
                short_name,
                unit,
            ) = struct.unpack(ldChan.fmt, f.read(struct.calcsize(ldChan.fmt)))
        name, short_name, unit = map(decode_string, [name, short_name, unit])
        raw_dtype_a = dtype_a
        raw_dtype = dtype

        def safe_get(lst, idx):
            if idx < 0 or idx >= len(lst):
                return None
            return lst[idx]

        if dtype_a in [0x07]:
            dtype = safe_get([None, np.float16, None, np.float32], dtype - 1)
        elif dtype_a in [0, 0x03, 0x05]:
            dtype = safe_get([None, np.int16, None, np.int32], dtype - 1)
        elif dtype_a == 0x06 and dtype == 0x04:
            dtype = np.uint32
        elif dtype_a == 0x08 and dtype == 0x08:
            dtype = np.dtype("<d")
        else:
            dtype = None
        return cls(
            _f,
            meta_ptr,
            prev_meta_ptr,
            next_meta_ptr,
            data_ptr,
            data_len,
            dtype,
            freq,
            shift,
            mul,
            scale,
            dec,
            name,
            short_name,
            unit,
            raw_dtype_a=raw_dtype_a,
            raw_dtype=raw_dtype,
        )

    def write(self, f, n):
        if self.dtype == np.float16 or self.dtype == np.float32:
            dtype_a = 0x07
            dtype = {np.float16: 2, np.float32: 4}[self.dtype]
        else:
            dtype_a = 0x05 if self.dtype == np.int32 else 0x03
            dtype = {np.int16: 2, np.int32: 4}[self.dtype]
        f.write(
            struct.pack(
                ldChan.fmt,
                self.prev_meta_ptr,
                self.next_meta_ptr,
                self.data_ptr,
                self.data_len,
                0x2EE1 + n,
                dtype_a,
                dtype,
                self.freq,
                self.shift,
                self.mul,
                self.scale,
                self.dec,
                self.name.encode(),
                self.short_name.encode(),
                self.unit.encode(),
            )
        )

    @property
    def data(self):
        if self.dtype is None:
            if self.raw_dtype_a is not None and self.raw_dtype is not None:
                raise ValueError(
                    f"Channel {self.name} has unknown data type "
                    f"(dtype_a=0x{self.raw_dtype_a:04x}, dtype=0x{self.raw_dtype:04x})"
                )
            raise ValueError(f"Channel {self.name} has unknown data type")
        if self._data is None:
            with open(self._f, "rb") as f:
                f.seek(self.data_ptr)
                raw_data = np.fromfile(f, count=self.data_len, dtype=self.dtype)
                if len(raw_data) != self.data_len:
                    self._data = None
                    raise ValueError(
                        f"Channel {self.name} data is incomplete: "
                        f"expected {self.data_len} samples, read {len(raw_data)}"
                    )
                self._data = (
                    raw_data / self.scale * pow(10.0, -self.dec) + self.shift
                ) * self.mul
        return self._data

    def __str__(self):
        return "chan %s (%s) [%s], %i Hz" % (
            self.name,
            self.short_name,
            self.unit,
            self.freq,
        )


def decode_string(raw_bytes):
    text_bytes = raw_bytes.split(b"\0", 1)[0].strip()
    if not text_bytes:
        return ""
    try:
        return text_bytes.decode("utf-8").strip()
    except UnicodeDecodeError:
        return text_bytes.decode("latin-1", errors="replace").strip()


def read_channels(f_, meta_ptr):
    chans = []
    while meta_ptr:
        chan_ = ldChan.fromfile(f_, meta_ptr)
        chans.append(chan_)
        meta_ptr = chan_.next_meta_ptr
    return chans


def read_ldfile(f_):
    with open(f_, "rb") as file_obj:
        head_ = ldHead.fromfile(file_obj)
    chans = read_channels(f_, head_.meta_ptr)
    return head_, chans


if __name__ == "__main__":
    import sys
    import os
    import glob
    from itertools import groupby
    import pandas as pd
    import matplotlib.pyplot as plt

    if len(sys.argv) != 2:
        print("Usage: ldparser.py /some/path/")
        exit(1)

    for f in glob.glob("%s/*.ld" % sys.argv[1]):
        print(os.path.basename(f))
        ld_file = ldData.fromfile(f)
        print(ld_file.head)
        print(list(map(str, ld_file)))
        print()
        for f, g in groupby(ld_file.channs, lambda x: x.freq):
            df = pd.DataFrame({i.name.lower(): i.data for i in g})
            df.plot()
            plt.show()
