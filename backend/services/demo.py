"""Illustrative weather and simplified geometry. Never used as a live fallback."""

from datetime import timedelta
import math
from domain.geometry import haversine
from .planner import assemble


def build_demo(data):
    cities = (
        {"label": "Chicago, Illinois", "lat": 41.8781, "lon": -87.6298},
        {"label": "Denver, Colorado", "lat": 39.7392, "lon": -104.9903},
    )
    paths = [
        [
            [-87.63, 41.88],
            [-89.1, 41.7],
            [-90.58, 41.6],
            [-93.62, 41.59],
            [-95.99, 41.26],
            [-98.37, 40.7],
            [-100.76, 41.13],
            [-102.62, 40.85],
            [-104.99, 39.74],
        ],
        [
            [-87.63, 41.88],
            [-89.65, 39.8],
            [-90.2, 38.63],
            [-92.33, 38.95],
            [-94.58, 39.1],
            [-96.68, 39.04],
            [-99.33, 38.88],
            [-101.05, 39.32],
            [-104.99, 39.74],
        ],
        [
            [-87.63, 41.88],
            [-89.4, 43.07],
            [-91.24, 43.8],
            [-93.27, 44.97],
            [-96.73, 43.55],
            [-99.1, 42.7],
            [-101.5, 42.4],
            [-103.66, 41.87],
            [-104.82, 41.14],
            [-104.99, 39.74],
        ],
    ]
    raw = []
    for i, path in enumerate(paths):
        # Densify only the illustrative fixture for map/linear-reference tests.
        points = []
        for a, b in zip(path, path[1:]):
            points.extend([[a[0] + (b[0] - a[0]) * t / 30, a[1] + (b[1] - a[1]) * t / 30] for t in range(30)])
        points.append(path[-1])
        distance = sum(haversine(a, b) for a, b in zip(points, points[1:])) * 1.13
        raw.append(
            {
                "geometry": {"type": "LineString", "coordinates": points},
                "distance": distance,
                "duration": distance / 24.5 + i * 800,
                "legs": [],
            }
        )

    def weather(points, start, end):
        times = [start.replace(minute=0, second=0, microsecond=0) + timedelta(hours=i) for i in range(80)]
        forecasts = {}
        for point in points:
            winds = [
                max(6, 14 + 34 * math.exp(-(((point[0] + 97 - h * 0.11) / 2.1) ** 2) - ((point[1] - 41.4) / 1.4) ** 2))
                for h in range(80)
            ]
            forecasts[point] = {
                "times": [t.timestamp() for t in times],
                "values": {
                    "wind_speed_10m": winds,
                    "wind_gusts_10m": [v + 8 for v in winds],
                    "rain": [max(0, 8 * math.sin(h / 8 + point[0])) for h in range(80)],
                    "showers": [0] * 80,
                    "snowfall": [max(0, 1.6 * math.cos(h / 7)) if point[0] < -102 else 0 for h in range(80)],
                },
            }
        return forecasts, []

    result = assemble(raw, *cities, data, weather_loader=weather)
    result["mode"] = "demo"
    result["warnings"] = [
        "Illustrative demo: simplified route geometry and simulated weather. Use Plan live routes for actual API data."
    ]
    return result
