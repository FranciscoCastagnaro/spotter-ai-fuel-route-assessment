"""Client for the Nominatim (OpenStreetMap) geocoder. Used only offline, by a management command."""

import requests
from django.conf import settings

NOMINATIM_URL = "https://nominatim.openstreetmap.org/search"
TIMEOUT = 10  # seconds


def nominatim_city_geocode(*, city: str, state: str) -> tuple[float, float] | None:
    """Return (lat, lon) for a US city, or None if it isn't found in that state."""
    resp = requests.get(
        NOMINATIM_URL,
        params={
            "city": city,
            "state": state,
            "country": "USA",
            "format": "json",
            "limit": 1,
            "addressdetails": 1,
        },
        headers={"User-Agent": f"spotter-ai-assessment ({settings.NOMINATIM_EMAIL})"},
        timeout=TIMEOUT,
    )
    resp.raise_for_status()
    data = resp.json()
    if not data:
        return None
    # Only trust the result if it is really in the state we asked for
    if data[0].get("address", {}).get("ISO3166-2-lvl4") != f"US-{state}":
        return None
    return float(data[0]["lat"]), float(data[0]["lon"])
