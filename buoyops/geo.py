"""Geodesy helpers for buoy positions and maintenance routes."""

from __future__ import annotations

import math
from typing import Iterable

EARTH_RADIUS_KM = 6371.0088


def _radians(value: float) -> float:
    return math.radians(float(value))


def haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    phi1 = _radians(lat1)
    phi2 = _radians(lat2)
    delta_phi = _radians(float(lat2) - float(lat1))
    delta_lambda = _radians(float(lon2) - float(lon1))
    term = (
        math.sin(delta_phi / 2) ** 2
        + math.cos(phi1) * math.cos(phi2) * math.sin(delta_lambda / 2) ** 2
    )
    return 2 * EARTH_RADIUS_KM * math.asin(min(1.0, math.sqrt(term)))


def bearing_degrees(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    phi1 = _radians(lat1)
    phi2 = _radians(lat2)
    delta_lambda = _radians(float(lon2) - float(lon1))
    y = math.sin(delta_lambda) * math.cos(phi2)
    x = math.cos(phi1) * math.sin(phi2) - math.sin(phi1) * math.cos(phi2) * math.cos(delta_lambda)
    return (math.degrees(math.atan2(y, x)) + 360.0) % 360.0


def point_distance_km(origin: dict, target: dict) -> float:
    return haversine_km(
        float(origin["latitude"]),
        float(origin["longitude"]),
        float(target["latitude"]),
        float(target["longitude"]),
    )


def bounding_box(points: Iterable[dict]) -> dict | None:
    rows = list(points)
    if not rows:
        return None
    latitudes = [float(row["latitude"]) for row in rows]
    longitudes = [float(row["longitude"]) for row in rows]
    return {
        "min_latitude": min(latitudes),
        "max_latitude": max(latitudes),
        "min_longitude": min(longitudes),
        "max_longitude": max(longitudes),
    }


def centroid(points: Iterable[dict]) -> dict | None:
    rows = list(points)
    if not rows:
        return None
    return {
        "latitude": round(sum(float(row["latitude"]) for row in rows) / len(rows), 6),
        "longitude": round(sum(float(row["longitude"]) for row in rows) / len(rows), 6),
    }


def within_radius(origin: dict, points: Iterable[dict], radius_km: float) -> list[dict]:
    selected = []
    for point in points:
        distance = point_distance_km(origin, point)
        if distance <= radius_km:
            selected.append({**point, "distance_km": round(distance, 3)})
    return sorted(selected, key=lambda row: (row["distance_km"], str(row.get("id", ""))))


def geo_probe() -> dict:
    origin = {"latitude": 31.0, "longitude": 121.0}
    target = {"latitude": 31.1, "longitude": 121.1}
    return {
        "distance_km": round(point_distance_km(origin, target), 3),
        "bearing_degrees": round(bearing_degrees(31.0, 121.0, 31.1, 121.1), 2),
        "centroid": centroid([origin, target]),
    }
