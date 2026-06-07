import re
from .channel import Channel


class TelemetryData:
    def __init__(self):
        self._channels = {}
        self._derived_channel_names = set()
        self._derived_channel_definitions = {}
        self._metadata = {}
        self._duration = 0.0
        self._ld_data = None
        self._skipped_channels = []

    @property
    def channels(self):
        return self._channels

    @property
    def metadata(self):
        return self._metadata

    @property
    def skipped_channels(self):
        return list(self._skipped_channels)

    @property
    def duration(self):
        return self._duration

    @property
    def derived_channel_names(self):
        return set(self._derived_channel_names)

    @property
    def derived_channel_definitions(self):
        return dict(self._derived_channel_definitions)

    def load_from_ld(self, filepath):
        import sys
        import os

        self._channels = {}
        self._derived_channel_names = set()
        self._derived_channel_definitions = {}
        self._metadata = {}
        self._duration = 0.0
        self._ld_data = None
        self._skipped_channels = []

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
            except (ValueError, AttributeError) as exc:
                self._skipped_channels.append((getattr(chan, "name", "Unknown"), str(exc)))
                continue

            freq = chan.freq if hasattr(chan, "freq") and chan.freq > 0 else 100
            unit = chan.unit if hasattr(chan, "unit") else None

            ch = Channel(name=chan.name, data=data, unit=unit, frequency=freq)
            self._channels[chan.name] = ch

        if not self._channels:
            if self._skipped_channels:
                raise ValueError("No readable telemetry channels were found.")
            raise ValueError("The file did not contain any telemetry channels.")

        if self._channels:
            first_channel = next(iter(self._channels.values()))
            if first_channel.frequency and first_channel.frequency > 0:
                self._duration = len(first_channel.data) / first_channel.frequency

    def get_channel(self, name):
        return self._channels.get(name)

    def get_channel_names(self):
        return list(self._channels.keys())

    def is_derived_channel(self, name):
        return name in self._derived_channel_names

    def get_derived_channel_definition(self, name):
        return self._derived_channel_definitions.get(name)

    def add_derived_channel(
        self,
        name,
        data,
        unit=None,
        frequency=None,
        overwrite=False,
        formula=None,
        base_channel=None,
        references=None,
    ):
        name = (name or "").strip()
        if not name:
            raise ValueError("Channel name is required.")
        if name in self._channels and name not in self._derived_channel_names:
            raise ValueError("Parsed log channels cannot be overwritten.")
        if name in self._derived_channel_names and not overwrite:
            raise ValueError("Derived channel already exists.")

        channel = Channel(name=name, data=data, unit=unit, frequency=frequency)
        self._channels[name] = channel
        self._derived_channel_names.add(name)
        self._derived_channel_definitions[name] = {
            "name": name,
            "unit": unit,
            "formula": formula,
            "base_channel": base_channel,
            "references": list(references or []),
        }
        return channel

    def clear_derived_channels(self):
        for name in list(self._derived_channel_names):
            self._channels.pop(name, None)
        self._derived_channel_names.clear()
        self._derived_channel_definitions.clear()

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
