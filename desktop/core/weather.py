"""
Weather providers.

Only the standard library is used, so the desktop app runs on a stock
Linux Mint install with nothing to pip install.

Open-Meteo is the default: free, no API key, worldwide coverage, and it
reports snowfall and snow depth per hour rather than just a text summary.
The National Weather Service is included as a US cross-check because it is
the authoritative source for winter weather here, and it is also key-free.
"""

from __future__ import annotations

import json
import socket
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import List, Optional, Tuple

from .decide import HourSample

USER_AGENT = "WeatherOrNot/0.1 (github.com/HoboChocolate/weatherornot)"
CM_PER_INCH = 2.54


class WeatherError(Exception):
    """Any failure to get usable weather data."""


def _get_json(url: str, timeout: float = 15.0) -> dict:
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT,
                                                   "Accept": "application/json"})
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            return json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        raise WeatherError("Weather service returned HTTP %s" % exc.code) from exc
    except (urllib.error.URLError, socket.timeout, TimeoutError) as exc:
        raise WeatherError("Could not reach the weather service: %s" % exc) from exc
    except json.JSONDecodeError as exc:
        raise WeatherError("Weather service sent something that wasn't JSON") from exc


# --------------------------------------------------------------------------
# Unit handling
#
# Open-Meteo defaults to cm for snowfall, mm for precipitation, metres for
# snow depth and Celsius for temperature - but it also reports the units it
# used, so we read them rather than trusting the defaults. A provider that
# quietly switches units should never silently change the decision.
# --------------------------------------------------------------------------

def _to_cm(value: Optional[float], unit: str) -> Optional[float]:
    if value is None:
        return None
    unit = (unit or "").strip().lower()
    if unit in ("cm", "centimetre", "centimeter"):
        return value
    if unit in ("m", "metre", "meter"):
        return value * 100.0
    if unit in ("mm", "millimetre", "millimeter"):
        return value / 10.0
    if unit in ("inch", "in", "inches", "″"):
        return value * CM_PER_INCH
    if unit in ("ft", "foot", "feet"):
        return value * 12 * CM_PER_INCH
    return value


def _to_mm(value: Optional[float], unit: str) -> Optional[float]:
    if value is None:
        return None
    unit = (unit or "").strip().lower()
    if unit in ("mm", "millimetre", "millimeter"):
        return value
    if unit in ("cm", "centimetre", "centimeter"):
        return value * 10.0
    if unit in ("inch", "in", "inches", "″"):
        return value * CM_PER_INCH * 10.0
    return value


def _to_celsius(value: Optional[float], unit: str) -> Optional[float]:
    if value is None:
        return None
    unit = (unit or "").strip().lower()
    if "f" in unit and "c" not in unit:
        return (value - 32.0) * 5.0 / 9.0
    return value


class OpenMeteoProvider:
    """Hourly snow/ice data from api.open-meteo.com. No key required."""

    name = "open-meteo"
    BASE = "https://api.open-meteo.com/v1/forecast"

    HOURLY_FIELDS = (
        "temperature_2m",
        "precipitation",
        "snowfall",
        "snow_depth",
        "weather_code",
    )

    def fetch(
        self,
        latitude: float,
        longitude: float,
        past_hours: int = 18,
        forecast_hours: int = 18,
        timezone_name: str = "auto",
    ) -> List[HourSample]:
        params = {
            "latitude": "%.4f" % latitude,
            "longitude": "%.4f" % longitude,
            "hourly": ",".join(self.HOURLY_FIELDS),
            "past_hours": str(int(past_hours)),
            "forecast_hours": str(int(forecast_hours)),
            "timezone": timezone_name,
        }
        payload = _get_json(self.BASE + "?" + urllib.parse.urlencode(params))
        return self._parse(payload)

    def _parse(self, payload: dict) -> List[HourSample]:
        hourly = payload.get("hourly") or {}
        units = payload.get("hourly_units") or {}
        times = hourly.get("time") or []
        if not times:
            raise WeatherError("Forecast came back with no hourly data")

        def column(key: str) -> list:
            values = hourly.get(key) or []
            # Pad so a short column can never shift the series out of step.
            return list(values) + [None] * (len(times) - len(values))

        temps = column("temperature_2m")
        precip = column("precipitation")
        snow = column("snowfall")
        depth = column("snow_depth")
        codes = column("weather_code")

        samples: List[HourSample] = []
        for index, stamp in enumerate(times):
            when = _parse_iso(stamp)
            if when is None:
                continue
            code = codes[index]
            samples.append(
                HourSample(
                    time=when,
                    temperature_c=_to_celsius(temps[index], units.get("temperature_2m", "")),
                    precipitation_mm=_to_mm(precip[index], units.get("precipitation", "")),
                    snowfall_cm=_to_cm(snow[index], units.get("snowfall", "")),
                    snow_depth_cm=_to_cm(depth[index], units.get("snow_depth", "")),
                    weather_code=int(code) if code is not None else None,
                )
            )
        if not samples:
            raise WeatherError("Forecast timestamps could not be understood")
        return samples


def _parse_iso(stamp: str) -> Optional[datetime]:
    """Parse the local-time stamps providers hand back ('2026-12-10T03:00')."""
    if not isinstance(stamp, str):
        return None
    text = stamp.strip().replace("Z", "")
    for fmt in ("%Y-%m-%dT%H:%M", "%Y-%m-%dT%H:%M:%S", "%Y-%m-%d %H:%M"):
        try:
            return datetime.strptime(text, fmt)
        except ValueError:
            continue
    try:  # last resort: let Python try, then drop the offset for naive maths
        parsed = datetime.fromisoformat(text)
        return parsed.replace(tzinfo=None)
    except ValueError:
        return None


class NwsProvider:
    """US National Weather Service gridpoint forecast. No key required.

    Kept deliberately simple: it is a cross-check on Open-Meteo for US
    locations, not the primary source, because its snowfall amounts come
    back in irregular time spans that have to be spread over hours.
    """

    name = "nws"
    POINTS = "https://api.weather.gov/points/%.4f,%.4f"

    def fetch(self, latitude: float, longitude: float, **_: object) -> List[HourSample]:
        meta = _get_json(self.POINTS % (latitude, longitude))
        grid_url = (meta.get("properties") or {}).get("forecastGridData")
        if not grid_url:
            raise WeatherError("NWS has no gridpoint for that location (US only)")
        grid = _get_json(grid_url)
        properties = grid.get("properties") or {}

        buckets: dict = {}

        def absorb(key: str, field: str, converter) -> None:
            block = properties.get(key) or {}
            unit = (block.get("uom") or "").split(":")[-1]
            for entry in block.get("values") or []:
                start, hours = _parse_nws_interval(entry.get("validTime", ""))
                if start is None or not hours:
                    continue
                raw = entry.get("value")
                if raw is None:
                    continue
                converted = converter(float(raw), unit)
                if converted is None:
                    continue
                share = converted / hours if field in ("snowfall_cm", "precipitation_mm") else converted
                for offset in range(hours):
                    slot = buckets.setdefault(start + timedelta(hours=offset), {})
                    slot[field] = share

        absorb("temperature", "temperature_c", _to_celsius)
        absorb("snowfallAmount", "snowfall_cm", _to_cm)
        absorb("quantitativePrecipitation", "precipitation_mm", _to_mm)

        samples = [
            HourSample(
                time=when,
                temperature_c=values.get("temperature_c"),
                precipitation_mm=values.get("precipitation_mm"),
                snowfall_cm=values.get("snowfall_cm"),
            )
            for when, values in sorted(buckets.items())
        ]
        if not samples:
            raise WeatherError("NWS gridpoint had no usable values")
        return samples


def _parse_nws_interval(valid_time: str) -> Tuple[Optional[datetime], int]:
    """'2026-12-10T03:00:00-07:00/PT6H' -> (start, 6)."""
    if "/" not in valid_time:
        return None, 0
    stamp, duration = valid_time.split("/", 1)
    try:
        start = datetime.fromisoformat(stamp).replace(tzinfo=None)
    except ValueError:
        start = _parse_iso(stamp)
    if start is None:
        return None, 0
    hours = 0
    number = ""
    in_time = False
    for char in duration:
        if char == "T":
            in_time = True
        elif char.isdigit():
            number += char
        elif char in "DH" and number:
            hours += int(number) * (24 if char == "D" and not in_time else 1)
            number = ""
        else:
            number = ""
    return start, max(hours, 1)


PROVIDERS = {
    OpenMeteoProvider.name: OpenMeteoProvider,
    NwsProvider.name: NwsProvider,
}


def get_provider(name: str):
    try:
        return PROVIDERS[name]()
    except KeyError:
        raise WeatherError("Unknown weather provider: %s" % name)


# --------------------------------------------------------------------------
# Current conditions - for the little weather picture at the bottom
# --------------------------------------------------------------------------

WMO_TEXT = {
    0: "Clear", 1: "Mainly clear", 2: "Partly cloudy", 3: "Overcast",
    45: "Fog", 48: "Freezing fog",
    51: "Light drizzle", 53: "Drizzle", 55: "Heavy drizzle",
    56: "Freezing drizzle", 57: "Freezing drizzle",
    61: "Light rain", 63: "Rain", 65: "Heavy rain",
    66: "Freezing rain", 67: "Freezing rain",
    71: "Light snow", 73: "Snow", 75: "Heavy snow", 77: "Snow grains",
    80: "Light showers", 81: "Showers", 82: "Heavy showers",
    85: "Snow showers", 86: "Heavy snow showers",
    95: "Thunderstorm", 96: "Thunderstorm with hail",
    99: "Thunderstorm with hail",
}

# Which picture to draw. The art is procedural, so these are shapes, not files.
WMO_ART = {
    "clear": (0, 1),
    "partly": (2,),
    "cloudy": (3,),
    "fog": (45, 48),
    "drizzle": (51, 53, 55),
    "rain": (61, 63, 65, 80, 81, 82),
    "ice": (56, 57, 66, 67),
    "snow": (71, 73, 75, 77, 85, 86),
    "thunder": (95, 96, 99),
}
_ART_BY_CODE = {code: art for art, codes in WMO_ART.items() for code in codes}


@dataclass
class Conditions:
    """What it's doing outside right now."""

    temperature_c: Optional[float] = None
    feels_like_c: Optional[float] = None
    wind_kph: Optional[float] = None
    precipitation_mm: Optional[float] = None
    snowfall_cm: Optional[float] = None
    weather_code: Optional[int] = None
    is_day: bool = True
    observed_at: Optional[datetime] = None
    error: Optional[str] = None

    @property
    def ok(self) -> bool:
        return self.error is None and self.temperature_c is not None

    @property
    def art(self) -> str:
        """Which picture to draw: clear, partly, cloudy, fog, rain, snow, ice..."""
        if self.weather_code is None:
            return "unknown"
        return _ART_BY_CODE.get(int(self.weather_code), "cloudy")

    @property
    def description(self) -> str:
        if self.error:
            return "Weather unavailable"
        if self.weather_code is None:
            return "Unknown"
        return WMO_TEXT.get(int(self.weather_code), "Unsettled")

    def temperature_text(self, units: str = "imperial") -> str:
        if self.temperature_c is None:
            return "--"
        if units == "metric":
            return "%.0f°" % self.temperature_c
        return "%.0f°" % (self.temperature_c * 9.0 / 5.0 + 32.0)

    def feels_like_text(self, units: str = "imperial") -> str:
        if self.feels_like_c is None:
            return ""
        if units == "metric":
            return "feels %.0f°C" % self.feels_like_c
        return "feels %.0f°F" % (self.feels_like_c * 9.0 / 5.0 + 32.0)

    def wind_text(self, units: str = "imperial") -> str:
        if self.wind_kph is None:
            return ""
        if units == "metric":
            return "%.0f km/h" % self.wind_kph
        return "%.0f mph" % (self.wind_kph * 0.621371)


CURRENT_FIELDS = (
    "temperature_2m",
    "apparent_temperature",
    "weather_code",
    "wind_speed_10m",
    "precipitation",
    "snowfall",
    "is_day",
)


def fetch_conditions(latitude: float, longitude: float,
                     timeout: float = 12.0) -> Conditions:
    """Current conditions from Open-Meteo. Never raises - check ``.ok``."""
    params = {
        "latitude": "%.4f" % latitude,
        "longitude": "%.4f" % longitude,
        "current": ",".join(CURRENT_FIELDS),
        "timezone": "auto",
    }
    url = OpenMeteoProvider.BASE + "?" + urllib.parse.urlencode(params)
    try:
        payload = _get_json(url, timeout=timeout)
    except WeatherError as exc:
        return Conditions(error=str(exc))
    except Exception as exc:
        return Conditions(error="Unexpected problem: %s" % exc)

    current = payload.get("current") or {}
    units = payload.get("current_units") or {}
    if not current:
        return Conditions(error="No current conditions in the response")

    code = current.get("weather_code")
    is_day = current.get("is_day")
    return Conditions(
        temperature_c=_to_celsius(current.get("temperature_2m"),
                                  units.get("temperature_2m", "")),
        feels_like_c=_to_celsius(current.get("apparent_temperature"),
                                 units.get("apparent_temperature", "")),
        wind_kph=_to_kph(current.get("wind_speed_10m"),
                         units.get("wind_speed_10m", "")),
        precipitation_mm=_to_mm(current.get("precipitation"),
                                units.get("precipitation", "")),
        snowfall_cm=_to_cm(current.get("snowfall"), units.get("snowfall", "")),
        weather_code=int(code) if code is not None else None,
        is_day=bool(is_day) if is_day is not None else True,
        observed_at=_parse_iso(current.get("time", "")) or datetime.now(),
    )


def _to_kph(value: Optional[float], unit: str) -> Optional[float]:
    if value is None:
        return None
    unit = (unit or "").strip().lower()
    if unit in ("km/h", "kmh", "kph"):
        return value
    if unit in ("m/s", "ms"):
        return value * 3.6
    if unit in ("mph",):
        return value / 0.621371
    if unit in ("kn", "kt", "knots"):
        return value * 1.852
    return value
