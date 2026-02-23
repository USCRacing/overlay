import re
from .channel import Channel


class TelemetryData:
    def __init__(self):
        self._channels = {}
        self._metadata = {}
        self._duration = 0.0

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
        from ldparser import ldfile

        ld = ldfile(filepath)
        self._metadata = {
            "filepath": filepath,
            "version": getattr(ld, "version", None),
            "created": getattr(ld, "created", None),
        }

        for channel in ld.channels:
            freq = (
                1.0 / channel.attrib.frequency
                if hasattr(channel, "attrib")
                and hasattr(channel.attrib, "frequency")
                and channel.attrib.frequency > 0
                else None
            )
            unit = (
                channel.attrib.unit
                if hasattr(channel, "attrib") and hasattr(channel.attrib, "unit")
                else None
            )

            ch = Channel(
                name=channel.name, data=channel.data, unit=unit, frequency=freq
            )
            self._channels[channel.name] = ch

        if self._channels:
            first_channel = next(iter(self._channels.values()))
            if first_channel.frequency:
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
