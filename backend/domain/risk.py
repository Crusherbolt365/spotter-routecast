"""Explicit continuous thresholds. Rain/snow table overlaps resolve upward."""

from __future__ import annotations
import math

LEVELS = ["Low", "Moderate", "High", "Severe", "No Travel"]


def classify(wind: float | None, rain: float | None, snow: float | None, load: float) -> dict:
    if any(v is None or not math.isfinite(v) or v < 0 for v in (wind, rain, snow)):
        return {"level": -1, "label": "No forecast", "driver": "missing weather", "conditions": {}}
    wind_level = sum(wind >= edge for edge in [25, 35, 45, 55])
    driver = "wind"
    if wind >= 55 or (wind >= 45 and load > 30000):
        wind_level = 4
        driver = "wind + load" if wind < 55 else "wind"
    elif wind >= 35 and load > 40000:
        wind_level = max(wind_level, 3)
        driver = "wind + load"
    rain_level = 4 if rain > 1 else sum(rain >= edge for edge in [0.1, 0.25, 0.5])
    snow_level = 4 if snow > 3 else sum(snow >= edge for edge in [0.5, 1, 2])
    conditions = {driver: wind_level, "rain": rain_level, "snow": snow_level}
    level = max(conditions.values())
    drivers = [name for name, value in conditions.items() if value == level]
    return {
        "level": level,
        "label": LEVELS[level],
        "driver": ", ".join(drivers) if level else "clear conditions",
        "conditions": conditions,
    }


def summarize(checkpoints: list[dict], duration_s: float) -> dict:
    miles = {i: sum(c["owned_miles"] for c in checkpoints if c["risk"]["level"] == i) for i in range(-1, 5)}
    covered = sum(miles[i] for i in range(5))
    return {
        "no_travel_mi": miles[4],
        "severe_mi": miles[3],
        "high_mi": miles[2],
        "moderate_mi": miles[1],
        "low_mi": miles[0],
        "no_forecast_mi": miles[-1],
        "avg_risk": sum(miles[i] * i for i in range(5)) / covered if covered else None,
        "coverage_pct": 100 * covered / max(sum(miles.values()), 0.001),
        "blocked": any(c["risk"]["level"] == 4 for c in checkpoints),
        "incomplete": any(c["risk"]["level"] < 0 for c in checkpoints),
        "duration_s": duration_s,
    }


def recommend(routes: list[dict]) -> tuple[str | None, str]:
    # Unknown weather and No Travel must never win by appearing to have zero risk.
    routes.sort(
        key=lambda r: (
            r["summary"]["blocked"],
            r["summary"]["incomplete"],
            r["summary"]["no_travel_mi"],
            r["summary"]["no_forecast_mi"],
            r["summary"]["severe_mi"],
            r["summary"]["high_mi"],
            r["summary"]["avg_risk"] if r["summary"]["avg_risk"] is not None else 5,
            r["duration_s"],
        )
    )
    for i, route in enumerate(routes):
        route["rank"] = i + 1
    eligible = [r for r in routes if not r["summary"]["blocked"] and not r["summary"]["incomplete"]]
    if not eligible:
        return (
            None,
            "No route can be recommended: every option has No Travel conditions or missing forecast coverage. Change departure and reassess.",
        )
    pick = eligible[0]
    s = pick["summary"]
    reason = f"Fewest Severe miles ({s['severe_mi']:.1f}), then High miles ({s['high_mi']:.1f}), average risk, and travel time."
    return pick["id"], reason
