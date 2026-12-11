from __future__ import annotations
import hashlib
import json
import logging
import threading
import time
import requests
from django.conf import settings
from django.core.cache import cache

logger = logging.getLogger(__name__)
_lock = threading.Lock()
_last: dict[str, float] = {}


class ProviderError(Exception):
    pass


def get_json(url: str, params: dict, ttl: int = 3600, throttle: str = "") -> dict | list:
    key = "provider:" + hashlib.sha256((url + json.dumps(params, sort_keys=True)).encode()).hexdigest()
    cached = cache.get(key)
    if cached is not None:
        return cached
    for attempt in range(2):
        if throttle:
            with _lock:
                time.sleep(max(0, 1.05 - (time.monotonic() - _last.get(throttle, 0))))
                _last[throttle] = time.monotonic()
        try:
            response = requests.get(
                url, params=params, timeout=(4, 15), headers={"User-Agent": settings.PROVIDER_USER_AGENT}
            )
            response.raise_for_status()
            result = response.json()
            cache.set(key, result, ttl)
            return result
        except (requests.RequestException, ValueError) as exc:
            logger.warning("Provider request failed (%s): %s", url.split("/")[2], type(exc).__name__)
            if attempt:
                raise ProviderError(
                    "An external data provider is unavailable. Try again shortly or use the labelled demo."
                ) from exc
            time.sleep(0.4)
    raise ProviderError("Provider did not respond")
