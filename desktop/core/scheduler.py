"""
Clock-time parsing, and noticing when the machine has been asleep.

Alarm scheduling itself lives in core.engine - this module keeps only the
pieces that have nothing to do with which alarm rings when.
"""

from __future__ import annotations

from datetime import datetime, time, timedelta
from typing import Optional, Tuple


def parse_hhmm(text: str, fallback: Tuple[int, int] = (6, 30)) -> time:
    try:
        hours, minutes = str(text).strip().split(":")
        return time(int(hours) % 24, int(minutes) % 60)
    except (ValueError, AttributeError):
        return time(*fallback)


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
