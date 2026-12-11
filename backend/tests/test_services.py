from datetime import datetime, timezone, timedelta
from unittest.mock import patch
import pytest
from django.core.cache import cache
from rest_framework.test import APIClient
from services.weather import parse_record, weather_at, fetch_weather
from services.http import ProviderError, get_json
from services.geocode import resolve
from services.routes import fetch_routes, overlaps
from api.serializers import PlanInput


@pytest.fixture(autouse=True)
def clear_cache():
    cache.clear()


def weather_record():
    return {
        "hourly_units": {"rain": "mm", "snowfall": "cm", "wind_speed_10m": "mp/h"},
        "hourly": {
            "time": ["2026-01-01T00:00", "2026-01-01T01:00"],
            "wind_speed_10m": [10, 20],
            "wind_gusts_10m": [15, 30],
            "rain": [25.4, 0],
            "showers": [2.54, 0],
            "snowfall": [2.54, 0],
        },
    }


def test_unit_conversion_includes_showers_but_not_snow_water():
    result = weather_at(parse_record(weather_record()), datetime(2026, 1, 1, tzinfo=timezone.utc))
    assert result["rain_in_hr"] == pytest.approx(1.1)
    assert result["snow_in_hr"] == pytest.approx(1)
    assert result["wind_mph"] == 10


def test_nearest_hour_tie_later_and_no_extrapolation():
    r = parse_record(weather_record())
    assert weather_at(r, datetime(2026, 1, 1, 0, 30, tzinfo=timezone.utc))["wind_mph"] == 20
    assert weather_at(r, datetime(2025, 12, 31, 23, 59, tzinfo=timezone.utc)) is None
    assert weather_at(r, datetime(2026, 1, 1, 1, 1, tzinfo=timezone.utc)) is None


def test_null_forecast_and_unexpected_units():
    r = weather_record()
    r["hourly"]["snowfall"][0] = None
    assert weather_at(parse_record(r), datetime(2026, 1, 1, tzinfo=timezone.utc)) is None
    r["hourly_units"]["snowfall"] = "inch"
    with pytest.raises(ProviderError):
        parse_record(r)


@patch("services.weather.get_json")
def test_batch_order_and_partial_failure(get):
    get.side_effect = [[weather_record(), weather_record()], ProviderError("unavailable")]
    start = datetime(2026, 1, 1, tzinfo=timezone.utc)
    values, warnings = fetch_weather([(0, 0), (1, 1)], start, start + timedelta(days=1))
    assert list(values) == [(0, 0), (1, 1)] and not warnings
    values, warnings = fetch_weather([(0, 0)], start, start + timedelta(days=1))
    assert not values and warnings


@patch("services.geocode.get_json")
def test_coordinates_bypass_geocoder(get):
    assert resolve("41.88, -87.63")["lon"] == -87.63
    get.assert_not_called()


@patch("services.http.requests.get")
def test_http_cache_and_timeout(get):
    get.return_value.json.return_value = {"results": [1]}
    assert get_json("https://example.com", {}) == {"results": [1]}
    get_json("https://example.com", {})
    assert get.call_count == 1
    assert get.call_args.kwargs["timeout"] == (4, 15)


def provider_route(offset=0):
    return {
        "geometry": {"type": "LineString", "coordinates": [[0, 0], [1, offset], [2, 0]]},
        "distance": 250000,
        "duration": 10000,
        "legs": [],
    }


@patch("services.routes.get_json")
def test_fallback_and_duplicate_routes(get):
    a, b, c = provider_route(), provider_route(1), provider_route(-1)
    get.side_effect = [{"code": "Ok", "routes": [a, a]}, {"code": "Ok", "routes": [b]}, {"code": "Ok", "routes": [c]}]
    result = fetch_routes({"lon": 0, "lat": 0}, {"lon": 2, "lat": 0})
    assert len(result) == 3
    assert get.call_count == 3
    assert result[1]["via_detour"]
    assert overlaps(a, a) and not overlaps(a, b)


@patch("services.routes.get_json")
def test_fewer_options_are_not_padded(get):
    get.return_value = {"code": "Ok", "routes": [provider_route()]}
    assert len(fetch_routes({"lon": 0, "lat": 0}, {"lon": 2, "lat": 0})) == 1


@patch("api.serializers.clock.now")
def test_offset_converts_to_utc(now):
    now.return_value = datetime(2026, 1, 1, tzinfo=timezone.utc)
    s = PlanInput(
        data={
            "origin": "Chicago",
            "destination": "Denver",
            "departure": "2026-01-01T06:00:00-06:00",
            "load_lb": 42000,
            "spacing_mi": 25,
        }
    )
    assert s.is_valid(), s.errors
    assert s.validated_data["departure"] == datetime(2026, 1, 1, 12, tzinfo=timezone.utc)


@pytest.mark.parametrize(
    "departure", ["2026-01-01T06:00", "not-a-date", "2025-01-01T00:00:00Z", "2027-01-01T00:00:00Z"]
)
@patch("api.serializers.clock.now")
def test_bad_dates_rejected(now, departure):
    now.return_value = datetime(2026, 1, 1, tzinfo=timezone.utc)
    s = PlanInput(
        data={"origin": "Chicago", "destination": "Denver", "departure": departure, "load_lb": 42000, "spacing_mi": 25}
    )
    assert not s.is_valid()


@patch("api.serializers.clock.now")
def test_demo_plan_contract_and_no_provider_calls(now):
    now.return_value = datetime(2026, 1, 1, tzinfo=timezone.utc)
    with patch("services.http.requests.get") as get:
        response = APIClient().post(
            "/api/demo", {"departure": "2026-01-01T06:00:00Z", "load_lb": 42000, "spacing_mi": 25}, format="json"
        )
    assert response.status_code == 200
    data = response.json()
    assert data["mode"] == "demo" and len(data["routes"]) == 3
    assert len(data["corridor"]["cells"][0]["risk"]) == 49
    for r in data["routes"]:
        assert r["checkpoints"][-1]["eta_utc"] == r["eta_arrival_utc"]
        assert sum(c["owned_miles"] for c in r["checkpoints"]) == pytest.approx(r["distance_mi"])
    get.assert_not_called()


@patch("api.views.build_plan")
def test_plan_view_uses_validated_input(build):
    now = datetime.now(timezone.utc) + timedelta(hours=1)
    build.return_value = {"routes": [], "mode": "live"}
    r = APIClient().post(
        "/api/plan",
        {
            "origin": "Chicago",
            "destination": "Denver",
            "departure": now.isoformat(),
            "load_lb": 42000,
            "spacing_mi": 25,
        },
        format="json",
    )
    assert r.status_code == 200
    assert build.call_args.args[0]["departure"].tzinfo == timezone.utc


@patch("api.views.build_plan", side_effect=ProviderError("Routing is unavailable"))
def test_upstream_failure_is_explicit(build):
    now = datetime.now(timezone.utc) + timedelta(hours=1)
    r = APIClient().post(
        "/api/plan",
        {
            "origin": "Chicago",
            "destination": "Denver",
            "departure": now.isoformat(),
            "load_lb": 42000,
            "spacing_mi": 25,
        },
        format="json",
    )
    assert r.status_code == 502 and r.json()["detail"] == "Routing is unavailable"


@pytest.mark.parametrize("load", ["NaN", "Infinity", "-Infinity"])
def test_nonfinite_load_rejected(load):
    now = datetime.now(timezone.utc) + timedelta(hours=1)
    s = PlanInput(data={"origin": "Chicago", "destination": "Denver", "departure": now.isoformat(), "load_lb": load})
    assert not s.is_valid()


def test_shifted_sampling_does_not_disguise_duplicate():
    a, b = provider_route(), provider_route()
    b["distance"] *= 1.04
    assert overlaps(a, b)


def test_incomplete_weather_arrays_are_rejected():
    record = weather_record()
    record["hourly"]["snowfall"] = []
    with pytest.raises(ProviderError):
        parse_record(record)


@patch("services.planner.resolve")
@patch("services.planner.fetch_routes")
@patch("services.weather.get_json")
def test_plan_orchestration_with_mocked_providers(weather_get, routes_get, geocode):
    geocode.side_effect = [{"label": "A", "lon": 0, "lat": 0}, {"label": "B", "lon": 2, "lat": 0}]
    routes_get.return_value = [provider_route()]
    # Provider outage is a partial-data result, never a falsely safe route.
    weather_get.side_effect = ProviderError("Weather unavailable")
    departure = (datetime.now(timezone.utc) + timedelta(hours=1)).isoformat()
    response = APIClient().post(
        "/api/plan",
        {"origin": "A city", "destination": "B city", "departure": departure, "load_lb": 42000},
        format="json",
    )
    assert response.status_code == 200
    data = response.json()
    assert data["mode"] == "live" and data["routes_found"] == 1
    assert data["recommended_route_id"] is None
    assert data["routes"][0]["summary"]["no_forecast_mi"] > 0
    assert data["warnings"]
