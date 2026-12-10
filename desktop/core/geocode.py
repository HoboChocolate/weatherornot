"""Turn a town name into coordinates, using Open-Meteo's free geocoder."""

from __future__ import annotations

import urllib.parse
from typing import List, Tuple

from .weather import WeatherError, _get_json

SEARCH = "https://geocoding-api.open-meteo.com/v1/search"


def search(name: str, count: int = 8) -> List[Tuple[str, float, float]]:
    """Return [(label, latitude, longitude), ...] for a place name."""
    query = (name or "").strip()
    if not query:
        return []
    params = {"name": query, "count": str(int(count)), "language": "en", "format": "json"}
    payload = _get_json(SEARCH + "?" + urllib.parse.urlencode(params))
    results = []
    for item in payload.get("results") or []:
        parts = [item.get("name")]
        if item.get("admin1"):
            parts.append(item["admin1"])
        if item.get("country"):
            parts.append(item["country"])
        label = ", ".join(part for part in parts if part)
        try:
            results.append((label, float(item["latitude"]), float(item["longitude"])))
        except (KeyError, TypeError, ValueError):
            continue
    if not results:
        raise WeatherError("No place found matching %r" % query)
    return results
