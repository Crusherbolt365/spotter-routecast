from datetime import datetime, timezone
import pytest
from domain.risk import classify, summarize, recommend
from domain.geometry import checkpoints


@pytest.mark.parametrize(
    "wind,load,level",
    [
        (0, 42000, 0),
        (24.999, 42000, 0),
        (25, 42000, 1),
        (34.999, 42000, 1),
        (35, 40000, 2),
        (35, 40001, 3),
        (44.999, 40001, 3),
        (45, 30000, 3),
        (45, 30001, 4),
        (54.999, 0, 3),
        (55, 0, 4),
        (55, 50000, 4),
    ],
)
def test_wind_load_boundaries(wind, load, level):
    assert classify(wind, 0, 0, load)["level"] == level


@pytest.mark.parametrize(
    "rain,level", [(0, 0), (0.09999, 0), (0.1, 1), (0.24999, 1), (0.25, 2), (0.49999, 2), (0.5, 3), (1, 3), (1.0001, 4)]
)
def test_rain_boundaries(rain, level):
    assert classify(0, rain, 0, 0)["level"] == level


@pytest.mark.parametrize(
    "snow,level", [(0, 0), (0.4999, 0), (0.5, 1), (0.9999, 1), (1, 2), (1.9999, 2), (2, 3), (3, 3), (3.0001, 4)]
)
def test_snow_boundaries(snow, level):
    assert classify(0, 0, snow, 0)["level"] == level


@pytest.mark.parametrize("value", [None, float("nan"), float("inf"), -1])
def test_invalid_weather_is_unknown(value):
    assert classify(value, 0, 0, 42000)["level"] == -1


def simple_route():
    return {
        "geometry": {"type": "LineString", "coordinates": [[0, 0], [1, 0], [2, 0]]},
        "distance": 100 * 1609.344,
        "duration": 10000,
        "legs": [{"annotation": {"distance": [50, 50], "duration": [1000, 9000]}}],
    }


@pytest.mark.parametrize("spacing,count", [(10, 11), (25, 5), (50, 3)])
def test_spacing_owned_miles_and_destination_eta(spacing, count):
    departure = datetime(2026, 1, 1, tzinfo=timezone.utc)
    result = checkpoints(simple_route(), spacing, departure)
    assert len(result) == count
    assert sum(c["owned_miles"] for c in result) == pytest.approx(100)
    assert result[-1]["elapsed_s"] == pytest.approx(10000)
    assert result[-1]["lon"] == pytest.approx(2)
    assert result[0]["owned_miles"] == spacing
    assert result[-1]["owned_miles"] == 0


def test_annotation_time_beats_uniform_speed():
    cp = checkpoints(simple_route(), 50, datetime(2026, 1, 1, tzinfo=timezone.utc))
    assert cp[1]["elapsed_s"] == 1000
    assert cp[1]["segment"][0] == [1, 0]
    assert cp[1]["segment"][-1] == [2, 0]


def test_mismatched_annotation_falls_back():
    route = simple_route()
    route["legs"] = []
    cp = checkpoints(route, 50, datetime(2026, 1, 1, tzinfo=timezone.utc))
    assert cp[1]["elapsed_s"] == pytest.approx(5000)


def route(name, levels, miles, duration=100):
    cp = [{"risk": {"level": level}, "owned_miles": mile} for level, mile in zip(levels, miles)]
    return {"id": name, "duration_s": duration, "summary": summarize(cp, duration)}


def test_mile_weighted_average_and_unknown_exclusion():
    s = route("r", [0, 3, -1], [90, 10, 20])["summary"]
    assert s["avg_risk"] == pytest.approx(0.3)
    assert s["no_forecast_mi"] == 20
    assert s["coverage_pct"] == pytest.approx(10000 / 120)


def test_recommendation_lexicographic_not_weighted_score():
    a = route("a", [3, 0], [1, 99], 10)
    b = route("b", [2], [100], 1000)
    assert recommend([a, b])[0] == "b"


def test_no_travel_and_unknown_never_recommended():
    assert recommend([route("blocked", [4], [1]), route("unknown", [-1], [10])])[0] is None
    assert recommend([route("safe", [2], [100]), route("unknown", [-1], [10])])[0] == "safe"


def test_destination_no_travel_still_blocks():
    assert route("r", [0, 4], [100, 0])["summary"]["blocked"]


def test_duration_breaks_final_tie():
    assert recommend([route("slow", [0], [10], 100), route("fast", [0], [10], 90)])[0] == "fast"
