from __future__ import annotations
from datetime import datetime, timedelta
import time
from domain.geometry import M_PER_MILE, checkpoints, corridor_points
from domain.risk import classify, recommend, summarize
from .geocode import resolve
from .routes import fetch_routes
from .weather import fetch_weather, weather_at


def build_plan(data: dict) -> dict:
    start = time.monotonic()
    origin, destination = resolve(data["origin"]), resolve(data["destination"])
    raw = fetch_routes(origin, destination)
    result = assemble(raw, origin, destination, data)
    result["elapsed_ms"] = round((time.monotonic() - start) * 1000)
    return result


def assemble(raw: list[dict], origin: dict, destination: dict, data: dict, weather_loader=fetch_weather) -> dict:
    departure, spacing, load = data["departure"], data["spacing_mi"], data["load_lb"]
    routes, cells = [], set()
    for i, route in enumerate(raw):
        cp = checkpoints(route, spacing, departure)
        cells.update(corridor_points(route))
        routes.append(
            {
                "id": f"route-{i + 1}",
                "name": f"Route {chr(65 + i)}",
                "via_detour": route.get("via_detour", False),
                "geometry": route["geometry"],
                "distance_mi": route["distance"] / M_PER_MILE,
                "duration_s": route["duration"],
                "eta_arrival_utc": (departure + timedelta(seconds=route["duration"])).isoformat(),
                "checkpoints": cp,
            }
        )
    all_points = cells | {(round(c["lon"], 2), round(c["lat"], 2)) for r in routes for c in r["checkpoints"]}
    max_seconds = max(r["duration_s"] for r in routes)
    forecasts, warnings = weather_loader(
        sorted(all_points),
        departure - timedelta(hours=1),
        departure + timedelta(seconds=max(max_seconds, 48 * 3600) + 3600),
    )

    def risk_at(record: dict | None, when: datetime) -> tuple[dict | None, dict]:
        weather = weather_at(record, when)
        return weather, classify(
            weather["wind_mph"] if weather else None,
            weather["rain_in_hr"] if weather else None,
            weather["snow_in_hr"] if weather else None,
            load,
        )

    hourly = {}
    for point in all_points:
        hourly[point] = [risk_at(forecasts.get(point), departure + timedelta(hours=h))[1]["level"] for h in range(49)]
    for route in routes:
        for cp in route["checkpoints"]:
            point = (round(cp["lon"], 2), round(cp["lat"], 2))
            cp["weather"], cp["risk"] = risk_at(forecasts.get(point), datetime.fromisoformat(cp["eta_utc"]))
            cp["hourly_risk"] = hourly[point]
        route["summary"] = summarize(route["checkpoints"], route["duration_s"])
    pick, reason = recommend(routes)
    if len(routes) < 3:
        warnings.append(f"{len(routes)} distinct route option(s) found; the provider could not supply three.")
    return {
        "origin": origin,
        "destination": destination,
        "departure_utc": departure.isoformat(),
        "spacing_mi": spacing,
        "load_lb": load,
        "routes_found": len(routes),
        "routes": routes,
        "recommended_route_id": pick,
        "recommendation_reason": reason,
        "warnings": warnings,
        "mode": "live",
        "generated_at_utc": datetime.now(departure.tzinfo).isoformat(),
        "corridor": {
            "hours": 49,
            "start_utc": departure.isoformat(),
            "cells": [{"lon": p[0], "lat": p[1], "risk": hourly[p]} for p in sorted(cells)],
        },
    }
