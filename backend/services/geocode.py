import re
from django.conf import settings
from .http import ProviderError, get_json


def resolve(query: str) -> dict:
    match = re.fullmatch(r"\s*(-?\d+(?:\.\d+)?)\s*,\s*(-?\d+(?:\.\d+)?)\s*", query)
    if match:
        lat, lon = map(float, match.groups())
        if not (-85 <= lat <= 85 and -180 <= lon <= 180):
            raise ProviderError("Coordinates must be latitude -85..85 and longitude -180..180.")
        return {"label": f"{lat:.4f}, {lon:.4f}", "lat": lat, "lon": lon}
    data = get_json(settings.GEOCODE_URL, {"name": query, "count": 5, "language": "en", "format": "json"}, 86400)
    results = data.get("results", [])
    if not results:
        raise ProviderError(f"Could not find '{query}'. Use city, state/country or latitude,longitude.")
    place = results[0]
    return {
        "label": ", ".join(str(place[k]) for k in ["name", "admin1", "country"] if place.get(k)),
        "lat": place["latitude"],
        "lon": place["longitude"],
    }
