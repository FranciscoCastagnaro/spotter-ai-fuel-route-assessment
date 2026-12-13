"""Client for the OpenRouteService API (geocoding + directions). No business logic here."""

import hashlib
import re

import requests
from django.conf import settings
from django.core.cache import cache

from core.exceptions import ApplicationError, ExternalServiceError

# api.openrouteservice.org was shut down on 2026-11-24 in favour of api.heigit.org
HEIGIT_BASE_URL = "https://api.heigit.org"
TIMEOUT = 15  # seconds

# "41.8781,-87.6298" -> lat, lon given directly, so no geocoding call is needed
COORDS_RE = re.compile(r"^\s*(-?\d+(?:\.\d+)?)\s*,\s*(-?\d+(?:\.\d+)?)\s*$")


def ors_geocode(text: str) -> tuple[float, float]:
    """Return (lon, lat) for a place in the USA. Results are cached."""
    match = COORDS_RE.match(text)
    if match:
        lat, lon = float(match.group(1)), float(match.group(2))
        return lon, lat

    normalized = text.strip().lower().encode()
    cache_key = f"geocode:{hashlib.md5(normalized).hexdigest()}"
    cached = cache.get(cache_key)
    if cached:
        return cached

    try:
        resp = requests.get(
            f"{HEIGIT_BASE_URL}/pelias/v1/search",
            params={
                "text": text,
                "boundary.country": "US",
                "size": 1,
            },
            headers={"Authorization": settings.ORS_API_KEY},
            timeout=TIMEOUT,
        )
        resp.raise_for_status()
    except requests.RequestException as exc:
        raise ExternalServiceError(f"Geocoding failed for '{text}': {exc}") from exc

    features = resp.json().get("features", [])
    if not features:
        raise ApplicationError(
            f"Location not found in the USA: '{text}'", extra={"location": text}
        )

    lon, lat = features[0]["geometry"]["coordinates"]
    cache.set(cache_key, (lon, lat), timeout=60 * 60 * 24)
    return lon, lat


def ors_route_get(
    *, start: tuple[float, float], finish: tuple[float, float]
) -> tuple[list[list[float]], float]:
    """
    One call to the directions API.
    start/finish are (lon, lat). Returns (list of [lon, lat] points, distance in miles).
    """
    try:
        resp = requests.post(
            f"{HEIGIT_BASE_URL}/openrouteservice/v2/directions/driving-car/geojson",
            json={"coordinates": [list(start), list(finish)]},
            headers={"Authorization": settings.ORS_API_KEY},
            timeout=TIMEOUT,
        )
        resp.raise_for_status()
    except requests.RequestException as exc:
        raise ExternalServiceError(f"Routing failed: {exc}") from exc

    feature = resp.json()["features"][0]
    coordinates = feature["geometry"]["coordinates"]
    distance_miles = feature["properties"]["summary"]["distance"] / 1609.344
    return coordinates, distance_miles
