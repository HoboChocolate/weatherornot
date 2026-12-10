"""
Working out which moments matter tonight, and noticing a sleeping laptop.

Kept separate from the GUI so the timing rules can be tested on their own.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, time, timedelta
from typing import Optional, Tuple


def parse_hhmm(text: str, fallback: Tuple[int, int] = (6, 30)) -> time:
    try:
        hours, minutes = str(text).strip().split(":")
        return time(int(hours) % 24, int(minutes) % 60)
    except (ValueError, AttributeError):
        return time(*fallback)


@dataclass
class Plan:
    """The three moments that matter for one night."""

    normal_at: datetime       # when you'd get up anyway
    early_at: datetime        # the earliest we might wake you
    first_check_at: datetime  # when to start asking the weather service
    window_start: datetime    # start of the overnight window we judge
    on_duty: bool             # is this alarm armed for this date at all


def build_plan(
    settings,
    now: Optional[datetime] = None,
) -> Plan:
    """Build the plan for the next alarm at or after ``now``."""
    now = now or datetime.now()
    alarm_time = parse_hhmm(settings.normal_alarm)
    days = set(settings.days or [])

    # Walk forward until we find a day the alarm is armed for, and whose
    # early alarm hasn't already passed.
    for ahead in range(0, 8):
        day: date = (now + timedelta(days=ahead)).date()
        normal_at = datetime.combine(day, alarm_time)
        early_at = normal_at - timedelta(minutes=max(0, settings.early_offset_minutes))
        if early_at <= now:
            continue
        if days and day.weekday() not in days:
            continue
        # Severity can pull the wake-up earlier still, so start checking
        # before the earliest moment we could possibly need to ring.
        max_bonus = max(
            0,
            getattr(settings, "heavy_bonus_minutes", 20)
            if getattr(settings, "scale_with_severity", True)
            else 0,
        )
        earliest_possible = early_at - timedelta(minutes=max_bonus)
        first_check_at = earliest_possible - timedelta(
            minutes=max(5, settings.check_lead_minutes)
        )
        window_start = datetime.combine(
            normal_at.date() - timedelta(days=1),
            time(max(0, min(23, settings.window_start_hour)), 0),
        )
        return Plan(
            normal_at=normal_at,
            early_at=early_at,
            first_check_at=first_check_at,
            window_start=window_start,
            on_duty=True,
        )

    # Nothing armed in the next week (no days selected, for instance).
    normal_at = datetime.combine(now.date(), alarm_time)
    return Plan(
        normal_at=normal_at,
        early_at=normal_at,
        first_check_at=normal_at,
        window_start=normal_at - timedelta(hours=12),
        on_duty=False,
    )


class SuspendWatcher:
    """Spots the gap when a laptop has been asleep.

    A desktop alarm that only compares "is it time yet?" every minute will
    sail straight past an alarm the machine slept through. This reports how
    long the gap was so the app can still ring inside its grace period.
    """

    def __init__(self, expected_interval: float = 1.0, tolerance: float = 10.0):
        self.expected_interval = expected_interval
        self.tolerance = tolerance
        self._last: Optional[datetime] = None

    def tick(self, now: Optional[datetime] = None) -> Optional[timedelta]:
        now = now or datetime.now()
        previous, self._last = self._last, now
        if previous is None:
            return None
        gap = now - previous
        if gap.total_seconds() > self.expected_interval + self.tolerance:
            return gap
        return None
