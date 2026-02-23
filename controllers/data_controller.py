from PyQt6.QtCore import QObject, pyqtSignal

from models import Channel, TelemetryData


class DataController(QObject):
    data_loaded = pyqtSignal()
    data_changed = pyqtSignal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self._telemetry_data = None
        self._ld_file_path = None

    @property
    def telemetry_data(self):
        return self._telemetry_data

    @property
    def ld_file_path(self):
        return self._ld_file_path

    @property
    def is_loaded(self):
        return self._telemetry_data is not None

    def load_ld_file(self, path):
        self._telemetry_data = TelemetryData()
        self._telemetry_data.load_from_ld(path)
        self._ld_file_path = path
        self.data_loaded.emit()
        self.data_changed.emit()

    def get_channel_names(self):
        if self._telemetry_data is None:
            return []
        return self._telemetry_data.get_channel_names()

    def get_channel_data(self, name):
        if self._telemetry_data is None:
            return None
        return self._telemetry_data.get_channel(name)

    def get_value_at_time(self, channel_name, time):
        channel = self.get_channel_data(channel_name)
        if channel is None:
            return None
        return channel.get_value_at_time(time)

    def get_all_values_at_time(self, time):
        if self._telemetry_data is None:
            return {}
        return self._telemetry_data.get_values_at_time(time)

    def find_channel(self, pattern):
        if self._telemetry_data is None:
            return []
        return self._telemetry_data.find_channels_by_pattern(pattern)
