import re
from .channel import Channel


class TelemetryData:
    def __init__(self):
        self._channels = {}
        self._metadata = {}
        self._duration = 0.0
        self._ld_data = None

    @property
    def channels(self):
        return self._channels

    @property
    def metadata(self):
        return self._metadata

    @property
    def duration(self):
        return self._duration

    def load_from_ld(self, filepath):
        import sys
        import os

        sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
        from parsers.ldparser import ldData

        self._ld_data = ldData.fromfile(filepath)

        self._metadata = {
            "filepath": filepath,
            "driver": getattr(self._ld_data.head, "driver", None),
            "vehicle": getattr(self._ld_data.head, "vehicleid", None),
            "venue": getattr(self._ld_data.head, "venue", None),
            "datetime": getattr(self._ld_data.head, "datetime", None),
            "short_comment": getattr(self._ld_data.head, "short_comment", None),
        }

        event = getattr(self._ld_data.head, "event", None)
        if event:
            self._metadata["event_name"] = getattr(event, "name", None)
            self._metadata["event_session"] = getattr(event, "session", None)
            self._metadata["event_comment"] = getattr(event, "comment", None)

        for chan in self._ld_data.channs:
            try:
                data = chan.data
            except (ValueError, AttributeError):
                continue

            freq = chan.freq if hasattr(chan, "freq") and chan.freq > 0 else 100
            unit = chan.unit if hasattr(chan, "unit") else None

            ch = Channel(name=chan.name, data=data, unit=unit, frequency=freq)
            self._channels[chan.name] = ch

        if self._channels:
            first_channel = next(iter(self._channels.values()))
            if first_channel.frequency and first_channel.frequency > 0:
                self._duration = len(first_channel.data) / first_channel.frequency

    def get_channel(self, name):
        return self._channels.get(name)

    def get_channel_names(self):
        return list(self._channels.keys())

    def get_values_at_time(self, time):
        values = {}
        for name, channel in self._channels.items():
            try:
                values[name] = channel.get_value_at_time(time)
            except ValueError:
                values[name] = None
        return values

    def find_channels_by_pattern(self, pattern):
        regex = re.compile(pattern, re.IGNORECASE)
        return [name for name in self._channels.keys() if regex.search(name)]
