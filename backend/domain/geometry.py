"""Linear referencing on the road polyline with annotated segment travel time."""

from __future__ import annotations
from bisect import bisect_right
from datetime import datetime, timedelta
import math

M_PER_MILE = 1609.344


def haversine(a: list, b: list) -> float:
    lon1, lat1, lon2, lat2 = map(math.radians, [*a, *b])
    h = math.sin((lat2 - lat1) / 2) ** 2 + math.cos(lat1) * math.cos(lat2) * math.sin((lon2 - lon1) / 2) ** 2
    return 6371008.8 * 2 * math.asin(math.sqrt(min(1, h)))


def references(route: dict) -> tuple[list, list]:
    coords = route["geometry"]["coordinates"]
    annotations = [leg.get("annotation", {}) for leg in route.get("legs", [])]
    distances = [d for a in annotations for d in a.get("distance", [])]
    if len(distances) != len(coords) - 1 or sum(distances) <= 0:
        distances = [haversine(a, b) for a, b in zip(coords, coords[1:])]
    durations = [d for a in annotations for d in a.get("duration", [])]
    if len(durations) != len(distances) or sum(durations) <= 0:
        durations = distances

    def cumulative(parts: list, total: float) -> list:
        scale = total / max(sum(parts), 1e-9)
        result = [0.0]
        for value in parts:
            result.append(result[-1] + value * scale)
        return result

    return cumulative(distances, route["distance"] / M_PER_MILE), cumulative(durations, route["duration"])


def locate(coords: list, miles: list, times: list, mile: float) -> tuple[list, float, int]:
    i = max(0, min(len(coords) - 2, bisect_right(miles, mile) - 1))
    f = max(0, min(1, (mile - miles[i]) / max(miles[i + 1] - miles[i], 1e-12)))
    position = [coords[i][axis] + f * (coords[i + 1][axis] - coords[i][axis]) for axis in [0, 1]]
    return position, times[i] + f * (times[i + 1] - times[i]), i


def checkpoints(route: dict, spacing: int, departure: datetime) -> list[dict]:
    coords = route["geometry"]["coordinates"]
    miles, times = references(route)
    total = miles[-1]
    positions = [i * spacing for i in range(math.ceil(total / spacing))] + [total]
    result = []
    for index, mile in enumerate(positions):
        point, seconds, segment_index = locate(coords, miles, times, mile)
        next_mile = positions[min(index + 1, len(positions) - 1)]
        end, _, end_index = locate(coords, miles, times, next_mile)
        result.append(
            {
                "index": index,
                "mile": mile,
                "lon": point[0],
                "lat": point[1],
                "eta_utc": (departure + timedelta(seconds=seconds)).isoformat(),
                "elapsed_s": seconds,
                "owned_miles": next_mile - mile,
                "segment": [point] + coords[segment_index + 1 : end_index + 1] + [end],
            }
        )
    return result


def corridor_points(route: dict) -> list[tuple]:
    coords = route["geometry"]["coordinates"]
    miles, times = references(route)
    points = []
    for mile in [i * 25 for i in range(math.ceil(miles[-1] / 25))] + [miles[-1]]:
        p, _, _ = locate(coords, miles, times, mile)
        q, _, _ = locate(coords, miles, times, min(miles[-1], mile + 1) if mile < miles[-1] else max(0, mile - 1))
        dx = (q[0] - p[0]) * math.cos(math.radians(p[1]))
        dy = q[1] - p[1]
        norm = max(math.hypot(dx, dy), 0.00001)
        for offset in [-12, 0, 12]:
            points.append(
                (
                    round(p[0] - dy / norm * offset / (69 * math.cos(math.radians(p[1]))), 2),
                    round(p[1] + dx / norm * offset / 69, 2),
                )
            )
    return points
