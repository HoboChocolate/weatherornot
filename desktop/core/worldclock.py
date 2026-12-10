"""
World clock.

Uses zoneinfo from the standard library, which reads the system tz database -
present on any Linux Mint install, so daylight saving is handled for free
rather than hard-coded as offsets that go stale twice a year.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import List, Optional, Tuple

try:
    from zoneinfo import ZoneInfo, available_timezones
    HAVE_ZONEINFO = True
except ImportError:  # Python < 3.9, or a system with no tz database
    ZoneInfo = None  # type: ignore
    available_timezones = None  # type: ignore
    HAVE_ZONEINFO = False


# A short list of cities worth offering, rather than all 600 IANA zones.
CITIES: Tuple[Tuple[str, str], ...] = (
    ("Billings", "America/Denver"),
    ("Honolulu", "Pacific/Honolulu"),
    ("Anchorage", "America/Anchorage"),
    ("Los Angeles", "America/Los_Angeles"),
    ("Phoenix", "America/Phoenix"),
    ("Denver", "America/Denver"),
    ("Chicago", "America/Chicago"),
    ("Mexico City", "America/Mexico_City"),
    ("New York", "America/New_York"),
    ("Toronto", "America/Toronto"),
    ("Bogota", "America/Bogota"),
    ("Sao Paulo", "America/Sao_Paulo"),
    ("Buenos Aires", "America/Argentina/Buenos_Aires"),
    ("Reykjavik", "Atlantic/Reykjavik"),
    ("London", "Europe/London"),
    ("Dublin", "Europe/Dublin"),
    ("Lisbon", "Europe/Lisbon"),
    ("Madrid", "Europe/Madrid"),
    ("Paris", "Europe/Paris"),
    ("Amsterdam", "Europe/Amsterdam"),
    ("Berlin", "Europe/Berlin"),
    ("Rome", "Europe/Rome"),
    ("Stockholm", "Europe/Stockholm"),
    ("Warsaw", "Europe/Warsaw"),
    ("Athens", "Europe/Athens"),
    ("Kyiv", "Europe/Kyiv"),
    ("Istanbul", "Europe/Istanbul"),
    ("Cairo", "Africa/Cairo"),
    ("Lagos", "Africa/Lagos"),
    ("Nairobi", "Africa/Nairobi"),
    ("Johannesburg", "Africa/Johannesburg"),
    ("Moscow", "Europe/Moscow"),
    ("Dubai", "Asia/Dubai"),
    ("Karachi", "Asia/Karachi"),
    ("Delhi", "Asia/Kolkata"),
    ("Dhaka", "Asia/Dhaka"),
    ("Bangkok", "Asia/Bangkok"),
    ("Jakarta", "Asia/Jakarta"),
    ("Singapore", "Asia/Singapore"),
    ("Hong Kong", "Asia/Hong_Kong"),
    ("Shanghai", "Asia/Shanghai"),
    ("Taipei", "Asia/Taipei"),
    ("Seoul", "Asia/Seoul"),
    ("Tokyo", "Asia/Tokyo"),
    ("Perth", "Australia/Perth"),
    ("Adelaide", "Australia/Adelaide"),
    ("Brisbane", "Australia/Brisbane"),
    ("Sydney", "Australia/Sydney"),
    ("Auckland", "Pacific/Auckland"),
)

DEFAULT_CLOCKS = ["Europe/London", "Asia/Tokyo", "America/New_York"]


def city_name(zone: str) -> str:
    for name, zone_id in CITIES:
        if zone_id == zone:
            return name
    # Unknown zone: make something readable out of the IANA name.
    return zone.rsplit("/", 1)[-1].replace("_", " ")


def zone_exists(zone: str) -> bool:
    if not HAVE_ZONEINFO:
        return False
    try:
        ZoneInfo(zone)
        return True
    except Exception:
        return False


def search_cities(text: str) -> List[Tuple[str, str]]:
    needle = (text or "").strip().lower()
    if not needle:
        return list(CITIES)
    return [
        (name, zone) for name, zone in CITIES
        if needle in name.lower() or needle in zone.lower()
    ]


class WorldClock:
    """One row on the world clock screen."""

    def __init__(self, zone: str):
        self.zone = zone
        self.name = city_name(zone)
        self._tz = None
        if HAVE_ZONEINFO:
            try:
                self._tz = ZoneInfo(zone)
            except Exception:
                self._tz = None

    @property
    def available(self) -> bool:
        return self._tz is not None

    def now(self, reference: Optional[datetime] = None) -> Optional[datetime]:
        if self._tz is None:
            return None
        reference = reference or datetime.now(timezone.utc)
        if reference.tzinfo is None:
            reference = reference.astimezone()
        return reference.astimezone(self._tz)

    def time_text(self, reference: Optional[datetime] = None,
                  twenty_four_hour: bool = False) -> str:
        there = self.now(reference)
        if there is None:
            return "--:--"
        if twenty_four_hour:
            return "%02d:%02d" % (there.hour, there.minute)
        hour = there.hour % 12 or 12
        return "%d:%02d" % (hour, there.minute)

    def meridiem(self, reference: Optional[datetime] = None) -> str:
        there = self.now(reference)
        if there is None:
            return ""
        return "AM" if there.hour < 12 else "PM"

    def is_daytime(self, reference: Optional[datetime] = None) -> bool:
        there = self.now(reference)
        if there is None:
            return True
        return 6 <= there.hour < 19

    def offset_text(self, reference: Optional[datetime] = None) -> str:
        """'Today, +7HRS' the way a phone puts it."""
        there = self.now(reference)
        if there is None:
            return "unavailable"
        here = (reference or datetime.now(timezone.utc)).astimezone()
        difference = _hours_between(there, here)

        day_word = "Today"
        if there.date() > here.date():
            day_word = "Tomorrow"
        elif there.date() < here.date():
            day_word = "Yesterday"

        if abs(difference) < 0.01:
            return "%s, same time" % day_word
        if abs(difference - round(difference)) < 0.01:
            amount = "%+d" % round(difference)
        else:
            amount = "%+.1f" % difference
        unit = "HR" if abs(difference) == 1 else "HRS"
        return "%s, %s%s" % (day_word, amount, unit)


def _hours_between(there: datetime, here: datetime) -> float:
    there_offset = there.utcoffset() or timedelta(0)
    here_offset = here.utcoffset() or timedelta(0)
    return (there_offset - here_offset).total_seconds() / 3600.0


class ClockList:
    def __init__(self, zones: Optional[List[str]] = None):
        self.clocks: List[WorldClock] = []
        for zone in (zones if zones is not None else DEFAULT_CLOCKS):
            self.add(zone)

    def __iter__(self):
        return iter(self.clocks)

    def __len__(self) -> int:
        return len(self.clocks)

    def add(self, zone: str) -> bool:
        if any(c.zone == zone for c in self.clocks):
            return False
        clock = WorldClock(zone)
        self.clocks.append(clock)
        return True

    def remove(self, zone: str) -> bool:
        before = len(self.clocks)
        self.clocks = [c for c in self.clocks if c.zone != zone]
        return len(self.clocks) != before

    def zones(self) -> List[str]:
        return [c.zone for c in self.clocks]
