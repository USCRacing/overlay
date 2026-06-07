import numpy as np


class Channel:
    def __init__(self, name, data, unit=None, frequency=None):
        self._name = name
        self._data = np.array(data) if not isinstance(data, np.ndarray) else data
        self._unit = unit
        self._frequency = frequency
        self._time_array_cache = None
        self._time_array_cache_length = None
        self._time_array_cache_frequency = None

    @property
    def name(self):
        return self._name

    @property
    def data(self):
        return self._data

    @property
    def unit(self):
        return self._unit

    @property
    def frequency(self):
        return self._frequency

    @property
    def min_value(self):
        finite = self._data[np.isfinite(self._data)]
        if len(finite) == 0:
            return float("nan")
        return float(np.min(finite))

    @property
    def max_value(self):
        finite = self._data[np.isfinite(self._data)]
        if len(finite) == 0:
            return float("nan")
        return float(np.max(finite))

    def get_value_at_time(self, time):
        time_array = self.get_time_array()
        if len(time_array) == 0:
            return float("nan")
        if time <= time_array[0]:
            return float(self._data[0])
        if time >= time_array[-1]:
            return float(self._data[-1])
        return float(np.interp(time, time_array, self._data))

    def get_time_array(self):
        if self._frequency is None or self._frequency <= 0:
            raise ValueError("Frequency must be positive to generate time array")
        data_length = len(self._data)
        if (
            self._time_array_cache is None
            or self._time_array_cache_length != data_length
            or self._time_array_cache_frequency != self._frequency
        ):
            self._time_array_cache = np.arange(data_length, dtype=float) / self._frequency
            self._time_array_cache_length = data_length
            self._time_array_cache_frequency = self._frequency
        return self._time_array_cache
