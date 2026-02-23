import numpy as np

EARTH_RADIUS_METERS = 6371000.0


def normalize_gps_to_origin(latitudes, longitudes, origin_lat=None, origin_lon=None):
    latitudes = np.asarray(latitudes, dtype=np.float64)
    longitudes = np.asarray(longitudes, dtype=np.float64)

    if origin_lat is None:
        origin_lat = np.mean(latitudes)
    if origin_lon is None:
        origin_lon = np.mean(longitudes)

    x = (longitudes - origin_lon) * np.cos(np.radians(origin_lat)) * 111319.9
    y = (latitudes - origin_lat) * 110574.0

    return x, y, origin_lat, origin_lon


def haversine_distance(lat1, lon1, lat2, lon2):
    lat1, lon1, lat2, lon2 = map(np.radians, [lat1, lon1, lat2, lon2])

    dlat = lat2 - lat1
    dlon = lon2 - lon1

    a = np.sin(dlat / 2) ** 2 + np.cos(lat1) * np.cos(lat2) * np.sin(dlon / 2) ** 2
    c = 2 * np.arctan2(np.sqrt(a), np.sqrt(1 - a))

    return EARTH_RADIUS_METERS * c


def gps_to_xy(lat, lon, ref_lat, ref_lon):
    x = (lon - ref_lon) * np.cos(np.radians(ref_lat)) * 111319.9
    y = (lat - ref_lat) * 110574.0
    return x, y


def xy_to_gps(x, y, ref_lat, ref_lon):
    lon = ref_lon + x / (np.cos(np.radians(ref_lat)) * 111319.9)
    lat = ref_lat + y / 110574.0
    return lat, lon


def calculate_track_bounds(latitudes, longitudes):
    latitudes = np.asarray(latitudes, dtype=np.float64)
    longitudes = np.asarray(longitudes, dtype=np.float64)

    return {
        "min_lat": np.min(latitudes),
        "max_lat": np.max(latitudes),
        "min_lon": np.min(longitudes),
        "max_lon": np.max(longitudes),
        "center_lat": np.mean(latitudes),
        "center_lon": np.mean(longitudes),
    }


def calculate_path_distances(latitudes, longitudes):
    latitudes = np.asarray(latitudes, dtype=np.float64)
    longitudes = np.asarray(longitudes, dtype=np.float64)

    if len(latitudes) < 2:
        return np.array([0.0])

    distances = np.zeros(len(latitudes))
    for i in range(1, len(latitudes)):
        distances[i] = distances[i - 1] + haversine_distance(
            latitudes[i - 1], longitudes[i - 1], latitudes[i], longitudes[i]
        )

    return distances


def find_closest_point_index(target_lat, target_lon, latitudes, longitudes):
    latitudes = np.asarray(latitudes, dtype=np.float64)
    longitudes = np.asarray(longitudes, dtype=np.float64)

    distances = np.array(
        [
            haversine_distance(target_lat, target_lon, lat, lon)
            for lat, lon in zip(latitudes, longitudes)
        ]
    )

    return np.argmin(distances)
