"""
Several alarms, each with its own schedule.

Two ways to schedule one, and they add together:

  * repeat days  - "every Mon-Fri", the usual weekly pattern
  * exact dates  - picked off the calendar, for one-offs like a 4am airport run

An alarm with neither repeats nor dates is a plain one-shot: it rings at the
next occurrence of its clock time and then switches itself off.

Pure logic, no GUI and no clock of its own - every function takes ``now``,
which is what makes it testable and what makes it portable to Kotlin/Swift.
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from datetime import date, datetime, time, timedelta
from typing import Dict, List, Optional

DAY_NAMES = ("Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun")
DAY_LETTERS = ("M", "T", "W", "T", "F", "S", "S")
WEEKDAYS = [0, 1, 2, 3, 4]
WEEKEND = [5, 6]
SEARCH_DAYS = 400  # how far ahead to look for a calendar date

# Snooze is a fixed set rather than a free number. Nobody wants a 7-minute
# snooze, and four clear choices are one tap instead of a fiddly slider.
SNOOZE_CHOICES = (1, 5, 10, 30)
DEFAULT_SNOOZE = 5

# The sound key lives here as a plain string so this module stays free of
# the audio code; core.alarmsound owns the tones and falls back on its own
# default if it is ever handed a name it doesn't know.
DEFAULT_SOUND = "chime"


def nearest_snooze(minutes) -> int:
    """Snap any stored value to the nearest offered choice."""
    try:
        wanted = float(minutes)
    except (TypeError, ValueError):
        return DEFAULT_SNOOZE
    return min(SNOOZE_CHOICES, key=lambda choice: (abs(choice - wanted), choice))


def new_id() -> str:
    return uuid.uuid4().hex[:12]


@dataclass
class Alarm:
    id: str = field(default_factory=new_id)
    label: str = "Alarm"
    hour: int = 6
    minute: int = 30
    days: List[int] = field(default_factory=lambda: list(WEEKDAYS))
    dates: List[str] = field(default_factory=list)       # ISO "2026-12-25"
    enabled: bool = True
    snow_aware: bool = True
    early_offset_minutes: int = 30
    snooze_minutes: int = DEFAULT_SNOOZE
    sound: str = DEFAULT_SOUND

    # -- housekeeping ----------------------------------------------------
    def __post_init__(self) -> None:
        self.hour = max(0, min(23, int(self.hour)))
        self.minute = max(0, min(59, int(self.minute)))
        self.days = sorted({int(d) for d in (self.days or []) if 0 <= int(d) <= 6})
        self.dates = sorted({d for d in (self.dates or []) if _valid_date(d)})
        self.early_offset_minutes = max(0, int(self.early_offset_minutes))
        # A config written before the fixed choices existed (or edited by
        # hand) gets snapped, so the picker can never show a value it has
        # no button for.
        self.snooze_minutes = nearest_snooze(self.snooze_minutes)
        self.sound = str(self.sound or DEFAULT_SOUND)

    @property
    def clock_time(self) -> time:
        return time(self.hour, self.minute)

    @property
    def is_one_shot(self) -> bool:
        return not self.days and not self.dates

    def time_text(self, twenty_four_hour: bool = False) -> str:
        if twenty_four_hour:
            return "%02d:%02d" % (self.hour, self.minute)
        hour = self.hour % 12 or 12
        return "%d:%02d" % (hour, self.minute)

    def meridiem(self) -> str:
        return "AM" if self.hour < 12 else "PM"

    def schedule_text(self) -> str:
        """'Mon-Fri', 'Weekends', 'Every day', 'Dec 25', 'Once'."""
        parts: List[str] = []
        if self.days:
            if self.days == list(range(7)):
                parts.append("Every day")
            elif self.days == WEEKDAYS:
                parts.append("Mon-Fri")
            elif self.days == WEEKEND:
                parts.append("Weekends")
            else:
                parts.append(" ".join(DAY_NAMES[d] for d in self.days))
        if self.dates:
            shown = [_pretty_date(d) for d in self.dates[:2]]
            if len(self.dates) > 2:
                shown.append("+%d" % (len(self.dates) - 2))
            parts.append(", ".join(shown))
        if not parts:
            parts.append("Once")
        return "  -  ".join(parts)

    # -- the only question that matters ----------------------------------
    def next_occurrence(self, now: Optional[datetime] = None) -> Optional[datetime]:
        """The next time this alarm should ring, or None if it never will."""
        if not self.enabled:
            return None
        now = now or datetime.now()
        candidates: List[datetime] = []

        if self.days:
            for ahead in range(0, 9):
                day = (now + timedelta(days=ahead)).date()
                if day.weekday() in self.days:
                    when = datetime.combine(day, self.clock_time)
                    if when > now:
                        candidates.append(when)
                        break

        for iso in self.dates:
            parsed = _parse_date(iso)
            if parsed is None:
                continue
            when = datetime.combine(parsed, self.clock_time)
            if when > now:
                candidates.append(when)

        if self.is_one_shot:
            when = datetime.combine(now.date(), self.clock_time)
            if when <= now:
                when = when + timedelta(days=1)
            candidates.append(when)

        return min(candidates) if candidates else None

    def earliest_possible(self, now: Optional[datetime] = None) -> Optional[datetime]:
        """How early this alarm could ring on a snow day."""
        when = self.next_occurrence(now)
        if when is None:
            return None
        if not self.snow_aware:
            return when
        return when - timedelta(minutes=self.early_offset_minutes)

    def retire_past_dates(self, now: Optional[datetime] = None) -> bool:
        """Drop calendar dates that have gone by. True if anything changed."""
        now = now or datetime.now()
        keep = [
            iso for iso in self.dates
            if (_parse_date(iso) or date.max) >= now.date()
        ]
        changed = keep != self.dates
        self.dates = keep
        return changed

    def toggle_date(self, day: date) -> bool:
        """Add or remove a calendar date. True if it is now set."""
        iso = day.isoformat()
        if iso in self.dates:
            self.dates.remove(iso)
            return False
        self.dates.append(iso)
        self.dates.sort()
        return True

    def toggle_day(self, weekday: int) -> bool:
        if weekday in self.days:
            self.days.remove(weekday)
            return False
        self.days.append(weekday)
        self.days.sort()
        return True

    # -- storage ---------------------------------------------------------
    def to_dict(self) -> Dict:
        return {
            "id": self.id,
            "label": self.label,
            "hour": self.hour,
            "minute": self.minute,
            "days": list(self.days),
            "dates": list(self.dates),
            "enabled": self.enabled,
            "snow_aware": self.snow_aware,
            "early_offset_minutes": self.early_offset_minutes,
            "snooze_minutes": self.snooze_minutes,
            "sound": self.sound,
        }

    @classmethod
    def from_dict(cls, raw: Dict) -> "Alarm":
        known = {
            "id", "label", "hour", "minute", "days", "dates", "enabled",
            "snow_aware", "early_offset_minutes", "snooze_minutes", "sound",
        }
        clean = {k: v for k, v in (raw or {}).items() if k in known}
        clean.setdefault("id", new_id())
        try:
            return cls(**clean)
        except (TypeError, ValueError):
            return cls()


class AlarmList:
    """The user's alarms, in display order (earliest clock time first)."""

    def __init__(self, alarms: Optional[List[Alarm]] = None):
        self.alarms: List[Alarm] = list(alarms or [])

    def __len__(self) -> int:
        return len(self.alarms)

    def __iter__(self):
        return iter(self.sorted())

    def sorted(self) -> List[Alarm]:
        return sorted(self.alarms, key=lambda a: (a.hour, a.minute, a.label))

    def get(self, alarm_id: str) -> Optional[Alarm]:
        for alarm in self.alarms:
            if alarm.id == alarm_id:
                return alarm
        return None

    def add(self, alarm: Optional[Alarm] = None) -> Alarm:
        alarm = alarm or Alarm(label="Alarm")
        self.alarms.append(alarm)
        return alarm

    def remove(self, alarm_id: str) -> bool:
        before = len(self.alarms)
        self.alarms = [a for a in self.alarms if a.id != alarm_id]
        return len(self.alarms) != before

    def enabled_alarms(self) -> List[Alarm]:
        return [a for a in self.alarms if a.enabled]

    def next_due(self, now: Optional[datetime] = None):
        """(alarm, when) for whichever alarm rings soonest, or (None, None)."""
        now = now or datetime.now()
        best = None
        for alarm in self.alarms:
            when = alarm.next_occurrence(now)
            if when is None:
                continue
            if best is None or when < best[1]:
                best = (alarm, when)
        return best if best else (None, None)

    def snow_aware_alarms(self) -> List[Alarm]:
        return [a for a in self.enabled_alarms() if a.snow_aware]

    def tidy(self, now: Optional[datetime] = None) -> bool:
        """Retire past one-off dates, and switch off spent alarms.

        The order matters: once a dated alarm's last date has gone by,
        clearing it would leave an alarm with no repeats and no dates, which
        ``Alarm`` treats as a plain one-shot - so it would quietly start
        ringing every morning at a time nobody asked for. An alarm that
        *had* dates and has run out of them is finished, not daily.
        """
        now = now or datetime.now()
        changed = False
        for alarm in self.alarms:
            had_dates = bool(alarm.dates)
            if alarm.retire_past_dates(now):
                changed = True
            if not alarm.enabled:
                continue
            spent_dated = had_dates and not alarm.dates and not alarm.days
            if spent_dated or alarm.next_occurrence(now) is None:
                alarm.enabled = False
                changed = True
        return changed

    def to_list(self) -> List[Dict]:
        return [a.to_dict() for a in self.sorted()]

    @classmethod
    def from_list(cls, raw) -> "AlarmList":
        alarms = [Alarm.from_dict(item) for item in (raw or []) if isinstance(item, dict)]
        return cls(alarms)

    @classmethod
    def default(cls) -> "AlarmList":
        return cls([
            Alarm(label="Work", hour=6, minute=30, days=list(WEEKDAYS),
                  snow_aware=True, early_offset_minutes=30),
        ])


# --------------------------------------------------------------------------
# small date helpers
# --------------------------------------------------------------------------

def _parse_date(iso: str) -> Optional[date]:
    try:
        year, month, day = (int(part) for part in str(iso).split("-"))
        return date(year, month, day)
    except (ValueError, TypeError):
        return None


def _valid_date(iso: str) -> bool:
    return _parse_date(iso) is not None


def _pretty_date(iso: str) -> str:
    parsed = _parse_date(iso)
    if parsed is None:
        return str(iso)
    return parsed.strftime("%b %d").replace(" 0", " ")
