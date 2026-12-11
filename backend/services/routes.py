"""Real alternatives first, then explicitly labelled via-waypoint detours."""

import math
from collections import defaultdict
from django.conf import settings
from domain.geometry import checkpoints, haversine
from datetime import datetime, timezone
from .http import ProviderError, get_json


def overlaps(a: dict, b: dict) -> bool:
    # Compare sparse samples with a denser spatial index. Sampling both routes
    # every five miles can miss the same road after a short detour shifts phase.
    if a["distance"] > b["distance"]:
        a, b = b, a
    departure = datetime(2026, 1, 1, tzinfo=timezone.utc)
    x = [(c["lon"], c["lat"]) for c in checkpoints(a, 5, departure)]
    y = [(c["lon"], c["lat"]) for c in checkpoints(b, 1, departure)]
    grid = defaultdict(list)
    for q in y:
        grid[(math.floor(q[0] / 0.02), math.floor(q[1] / 0.02))].append(q)
    same = 0
    for p in x:
        gx, gy = math.floor(p[0] / 0.02), math.floor(p[1] / 0.02)
        candidates = [q for dx in [-1, 0, 1] for dy in [-1, 0, 1] for q in grid[(gx + dx, gy + dy)]]
        same += any(haversine(p, q) < 1000 for q in candidates)
    return same / max(1, len(x)) > 0.8


def fetch_routes(origin: dict, destination: dict) -> list[dict]:
    a, b = [origin["lon"], origin["lat"]], [destination["lon"], destination["lat"]]
    if haversine(a, b) < 1609:
        raise ProviderError("Origin and destination must be at least one mile apart.")
    candidates = []

    def request(points, via=False):
        path = ";".join(f"{p[0]:.5f},{p[1]:.5f}" for p in points)
        data = get_json(
            f"{settings.OSRM_URL}/route/v1/driving/{path}",
            {
                "alternatives": "true",
                "overview": "full",
                "geometries": "geojson",
                "annotations": "distance,duration",
                "steps": "false",
            },
            throttle="routing",
        )
        if data.get("code") != "Ok":
            raise ProviderError("No drivable route was found between those locations.")
        for route in data.get("routes", []):
            if len(route.get("geometry", {}).get("coordinates", [])) < 2:
                continue
            if route["distance"] > 3000 * 1609.344:
                continue
            if any(overlaps(route, previous) for previous in candidates):
                continue
            route["via_detour"] = via
            candidates.append(route)
            if len(candidates) == 3:
                break

    request([a, b])
    mid = [(a[0] + b[0]) / 2, (a[1] + b[1]) / 2]
    coslat = math.cos(math.radians(mid[1]))
    dx, dy = (b[0] - a[0]) * coslat, b[1] - a[1]
    for side in [-1, 1]:
        if len(candidates) >= 3:
            break
        via = [mid[0] - side * dy * 0.18 / coslat, mid[1] + side * dx * 0.18]
        try:
            request([a, via, b], via=True)
        except ProviderError:
            continue
    if not candidates:
        raise ProviderError("No route within the 3,000-mile planning limit was found.")
    return candidates[:3]
