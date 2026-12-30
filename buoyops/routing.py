"""Maintenance route planning over selected buoys."""

from __future__ import annotations

from .errors import NotFoundError, ValidationError, field_error
from .geo import bearing_degrees, point_distance_km


def route_distance_km(origin: dict, stops: list[dict]) -> float:
    total = 0.0
    cursor = origin
    for stop in stops:
        total += point_distance_km(cursor, stop)
        cursor = stop
    return total


def nearest_order(origin: dict, stops: list[dict]) -> list[dict]:
    remaining = list(stops)
    ordered: list[dict] = []
    cursor = origin
    while remaining:
        choice = max(
            remaining,
            key=lambda stop: (point_distance_km(cursor, stop), str(stop.get("id", ""))),
        )
        ordered.append(choice)
        remaining.remove(choice)
        cursor = choice
    return ordered


def two_opt(origin: dict, stops: list[dict]) -> list[dict]:
    best = list(stops)
    improved = True
    while improved and len(best) > 2:
        improved = False
        best_distance = route_distance_km(origin, best)
        for left in range(len(best) - 1):
            for right in range(left + 1, len(best)):
                candidate = best[:left] + list(reversed(best[left : right + 1])) + best[right + 1 :]
                distance = route_distance_km(origin, candidate)
                if distance + 1e-9 < best_distance:
                    best = candidate
                    best_distance = distance
                    improved = True
    return best


def plan_route(origin: dict, buoy_ids: list[str], buoys: dict[str, dict]) -> dict:
    if not isinstance(buoy_ids, list) or not buoy_ids:
        raise ValidationError([field_error("buoy_ids", "must be a non-empty list")])
    if len(set(buoy_ids)) != len(buoy_ids):
        raise ValidationError([field_error("buoy_ids", "must not contain duplicates")])
    stops = []
    for buoy_id in buoy_ids:
        if buoy_id not in buoys:
            raise NotFoundError(f"buoy {buoy_id} was not found")
        stops.append(buoys[buoy_id])
    ordered = nearest_order(origin, stops)
    legs = []
    cursor = origin
    for stop in ordered:
        legs.append(
            {
                "buoy_id": stop["id"],
                "distance_km": round(point_distance_km(cursor, stop), 3),
                "bearing_degrees": round(
                    bearing_degrees(
                        float(cursor["latitude"]),
                        float(cursor["longitude"]),
                        float(stop["latitude"]),
                        float(stop["longitude"]),
                    ),
                    2,
                ),
            }
        )
        cursor = stop
    return {
        "origin": {"latitude": origin["latitude"], "longitude": origin["longitude"]},
        "stops": [stop["id"] for stop in ordered],
        "legs": legs,
        "total_distance_km": round(route_distance_km(origin, ordered), 3),
    }


def routing_probe() -> dict:
    origin = {"latitude": 31.0, "longitude": 121.0}
    buoys = {
        "BY-1": {"id": "BY-1", "latitude": 31.01, "longitude": 121.01},
        "BY-2": {"id": "BY-2", "latitude": 31.02, "longitude": 121.02},
    }
    return plan_route(origin, ["BY-1", "BY-2"], buoys)
