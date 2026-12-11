"""Request metric precipitation explicitly; snowfall is cm, rain is mm."""

from __future__ import annotations
from bisect import bisect_left
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
import math
from django.conf import settings
from .http import ProviderError, get_json

FIELDS = ["wind_speed_10m", "wind_gusts_10m", "rain", "showers", "snowfall"]


def parse_record(record: dict) -> dict:
    hourly = record.get("hourly", {})
    units = record.get("hourly_units", {})
    if units.get("rain") != "mm" or units.get("snowfall") != "cm" or units.get("wind_speed_10m") != "mp/h":
        raise ProviderError("Weather provider returned unexpected units.")
    raw_times = hourly.get("time", [])
    if not raw_times or any(len(hourly.get(field, [])) != len(raw_times) for field in FIELDS):
        raise ProviderError("Weather provider returned an incomplete hourly series.")
    try:
        times = [datetime.fromisoformat(t).replace(tzinfo=timezone.utc).timestamp() for t in raw_times]
    except (TypeError, ValueError) as exc:
        raise ProviderError("Weather provider returned invalid timestamps.") from exc
    if any(b <= a for a, b in zip(times, times[1:])):
        raise ProviderError("Weather provider returned unordered timestamps.")
    return {"times": times, "values": hourly}


def weather_at(record: dict | None, when: datetime) -> dict | None:
    if not record or not record["times"]:
        return None
    times, stamp = record["times"], when.timestamp()
    if stamp < times[0] or stamp > times[-1]:
        return None
    upper = bisect_left(times, stamp)
    lower = max(0, upper - 1)
    index = lower if stamp - times[lower] < times[upper] - stamp else upper
    values = {f: record["values"].get(f, [None] * len(times))[index] for f in FIELDS}
    if any(values[f] is None or not math.isfinite(values[f]) for f in FIELDS):
        return None
    return {
        "wind_mph": values["wind_speed_10m"],
        "gust_mph": values["wind_gusts_10m"],
        "rain_in_hr": (values["rain"] + values["showers"]) / 25.4,
        "snow_in_hr": values["snowfall"] / 2.54,
    }


def fetch_weather(points: list[tuple], start: datetime, end: datetime) -> tuple[dict, list[str]]:
    points = list(dict.fromkeys(points))
    # The public forecast ends at day 16. Later arrival points stay unknown.
    last = min(end.date(), (datetime.now(timezone.utc) + timedelta(days=15)).date())
    chunks = [points[i : i + 60] for i in range(0, len(points), 60)]

    def fetch(chunk):
        data = get_json(
            settings.WEATHER_URL,
            {
                "latitude": ",".join(str(p[1]) for p in chunk),
                "longitude": ",".join(str(p[0]) for p in chunk),
                "hourly": ",".join(FIELDS),
                "wind_speed_unit": "mph",
                "precipitation_unit": "mm",
                "timezone": "UTC",
                "start_date": start.date().isoformat(),
                "end_date": last.isoformat(),
            },
            1800,
        )
        records = data if isinstance(data, list) else [data]
        if len(records) != len(chunk):
            raise ProviderError("Weather response length did not match the requested locations.")
        return {point: parse_record(record) for point, record in zip(chunk, records)}

    result, warnings = {}, []
    with ThreadPoolExecutor(max_workers=2) as pool:
        futures = [pool.submit(fetch, chunk) for chunk in chunks]
        for future in futures:
            try:
                result.update(future.result())
            except ProviderError as exc:
                warnings.append(str(exc))
    if len(result) < len(points):
        warnings.append("Some weather cells are unavailable; uncovered routes will not be recommended.")
    return result, list(dict.fromkeys(warnings))
