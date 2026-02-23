import numpy as np


def interpolate_value(x, x_array, y_array):
    if x <= x_array[0]:
        return float(y_array[0])
    if x >= x_array[-1]:
        return float(y_array[-1])
    return float(np.interp(x, x_array, y_array))


def normalize_coordinates(lat_array, lon_array):
    lat_array = np.array(lat_array)
    lon_array = np.array(lon_array)
    origin_lat = lat_array[0]
    origin_lon = lon_array[0]
    meters_per_degree_lat = 111320.0
    meters_per_degree_lon = 111320.0 * np.cos(np.radians(origin_lat))
    x = (lon_array - origin_lon) * meters_per_degree_lon
    y = (lat_array - origin_lat) * meters_per_degree_lat
    return x, y


def calculate_distance(lat1, lon1, lat2, lon2):
    R = 6371000.0
    lat1_rad = np.radians(lat1)
    lat2_rad = np.radians(lat2)
    delta_lat = np.radians(lat2 - lat1)
    delta_lon = np.radians(lon2 - lon1)
    a = (
        np.sin(delta_lat / 2) ** 2
        + np.cos(lat1_rad) * np.cos(lat2_rad) * np.sin(delta_lon / 2) ** 2
    )
    c = 2 * np.arctan2(np.sqrt(a), np.sqrt(1 - a))
    return R * c


def smooth_data(data, window_size):
    data = np.array(data)
    if window_size < 1:
        return data
    if len(data) < window_size:
        return data
    window = np.ones(window_size) / window_size
    smoothed = np.convolve(data, window, mode="same")
    return smoothed
