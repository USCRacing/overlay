import numpy as np


class Channel:
    def __init__(self, name, data, unit=None, frequency=None):
        self._name = name
        self._data = np.array(data) if not isinstance(data, np.ndarray) else data
        self._unit = unit
        self._frequency = frequency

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
        return float(np.nanmin(self._data))

    @property
    def max_value(self):
        return float(np.nanmax(self._data))

    def get_value_at_time(self, time):
        time_array = self.get_time_array()
        if time <= time_array[0]:
            return float(self._data[0])
        if time >= time_array[-1]:
            return float(self._data[-1])
        return float(np.interp(time, time_array, self._data))

    def get_time_array(self):
        if self._frequency is None or self._frequency <= 0:
            raise ValueError("Frequency must be positive to generate time array")
        return np.arange(len(self._data)) / self._frequency
