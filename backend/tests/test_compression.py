import gzip
import json
from datetime import datetime, timedelta, timezone

from rest_framework.test import APIClient


def test_large_plan_response_supports_gzip():
    departure = (datetime.now(timezone.utc) + timedelta(hours=1)).isoformat()
    response = APIClient().post(
        "/api/demo",
        {"departure": departure, "load_lb": 42000, "spacing_mi": 25},
        format="json",
        HTTP_ACCEPT_ENCODING="gzip",
    )
    assert response.status_code == 200
    assert response["Content-Encoding"] == "gzip"
    decoded = gzip.decompress(response.content)
    assert len(response.content) < len(decoded) / 2
    assert json.loads(decoded)["mode"] == "demo"
