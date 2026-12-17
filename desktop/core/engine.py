"""
The bit that decides what rings and when.

Lives apart from the interface so it can be tested against a fake clock and
ported to Android and iOS as-is. The GUI's job is to call ``tick`` once a
second and do as it's told.

One forecast serves every snow-aware alarm: the weather doesn't differ
between your 6:30 and your partner's 7:00, so the window runs from the
evening before to the earliest moment any snow-aware alarm could ring.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, time, timedelta
from typing import Dict, List, Optional, Tuple

from .alarms import Alarm, AlarmList
from .decide import CM_PER_INCH, Decision, Thresholds


@dataclass
class Target:
    """One alarm and the moment it will actually ring."""

    alarm: Alarm
    normal_at: datetime
    target_at: datetime
    early: bool = False
    extra_minutes: int = 0

    @property
    def minutes_earlier(self) -> int:
        return int(round((self.normal_at - self.target_at).total_seconds() / 60.0))


def thresholds_from(settings) -> Thresholds:
    return Thresholds(
        snow_cm=max(0.05, settings.snow_threshold_inches * CM_PER_INCH),
        ice_triggers_alone=settings.ice_triggers_alone,
        wake_early_on_data_failure=settings.wake_early_on_data_failure,
        moderate_bonus_minutes=10 if settings.scale_with_severity else 0,
        heavy_bonus_minutes=20 if settings.scale_with_severity else 0,
    )


class Engine:
    def __init__(self, settings):
        self.settings = settings
        self.alarms: AlarmList = settings.alarm_list()
        self.decision: Optional[Decision] = None
        self.decision_window: Optional[Tuple[datetime, datetime]] = None
        self.last_check_at: Optional[datetime] = None
        self.checking = False
        self._fired: Dict[str, datetime] = {}
        self._snoozes: Dict[str, datetime] = {}

    # -- settings ---------------------------------------------------------
    def reload(self, settings) -> None:
        self.settings = settings
        self.alarms = settings.alarm_list()
        self.invalidate()

    def commit(self) -> None:
        """Push the in-memory alarm list back into settings for saving."""
        self.settings.store_alarms(self.alarms)

    def invalidate(self) -> None:
        """Forget the current forecast - thresholds or alarms changed."""
        self.decision = None
        self.decision_window = None
        self.last_check_at = None

    # -- what rings when ---------------------------------------------------
    def max_bonus(self) -> int:
        return 20 if self.settings.scale_with_severity else 0

    def target_for(self, alarm: Alarm, now: datetime) -> Optional[Target]:
        normal_at = alarm.next_occurrence(now)
        if normal_at is None:
            return None
        target_at = normal_at
        early = False
        extra = 0
        if alarm.snow_aware and self._decision_applies(normal_at, now):
            decision = self.decision
            if decision is not None and decision.trigger:
                extra = decision.extra_minutes
                target_at = normal_at - timedelta(
                    minutes=alarm.early_offset_minutes + extra)
                early = True
        return Target(alarm=alarm, normal_at=normal_at, target_at=target_at,
                      early=early, extra_minutes=extra)

    def targets(self, now: Optional[datetime] = None) -> List[Target]:
        now = now or datetime.now()
        found = []
        for alarm in self.alarms.enabled_alarms():
            target = self.target_for(alarm, now)
            if target is not None:
                found.append(target)
        return sorted(found, key=lambda t: t.target_at)

    def soonest(self, now: Optional[datetime] = None) -> Optional[Target]:
        found = self.targets(now)
        return found[0] if found else None

    # -- the forecast window -----------------------------------------------
    def forecast_window(self, now: Optional[datetime] = None
                        ) -> Optional[Tuple[datetime, datetime]]:
        """(start, end) of the overnight stretch we judge, or None."""
        now = now or datetime.now()
        earliest: Optional[datetime] = None
        for alarm in self.alarms.snow_aware_alarms():
            when = alarm.next_occurrence(now)
            if when is None:
                continue
            candidate = when - timedelta(
                minutes=alarm.early_offset_minutes + self.max_bonus())
            if earliest is None or candidate < earliest:
                earliest = candidate
        if earliest is None:
            return None
        start = datetime.combine(
            earliest.date() - timedelta(days=1),
            time(max(0, min(23, self.settings.window_start_hour)), 0),
        )
        # An alarm later the same day (an afternoon nap alarm, say) would
        # otherwise get a window starting 30-odd hours back.
        if (earliest - start) > timedelta(hours=26):
            start = earliest - timedelta(hours=14)
        return start, earliest

    def first_check_at(self, now: Optional[datetime] = None) -> Optional[datetime]:
        window = self.forecast_window(now)
        if window is None:
            return None
        return window[1] - timedelta(minutes=max(5, self.settings.check_lead_minutes))

    def _decision_applies(self, normal_at: datetime, now: datetime) -> bool:
        """Is the forecast we hold the right one for this alarm?"""
        if self.decision is None or self.decision_window is None:
            return False
        window_end = self.decision_window[1]
        # Same morning: the alarm must not be more than a day past the window.
        return timedelta(0) <= (normal_at - window_end) <= timedelta(hours=18)

    def should_check(self, now: Optional[datetime] = None) -> bool:
        now = now or datetime.now()
        if self.checking:
            return False
        window = self.forecast_window(now)
        first = self.first_check_at(now)
        if window is None or first is None:
            return False
        if not (first <= now < window[1]):
            return False
        if self.decision_window != window:
            return True
        if self.last_check_at is None:
            return True
        gap = timedelta(minutes=max(5, self.settings.recheck_every_minutes))
        return (now - self.last_check_at) >= gap

    def note_check_started(self, now: Optional[datetime] = None) -> None:
        self.checking = True
        self.last_check_at = now or datetime.now()

    def note_decision(self, decision: Decision,
                      window: Tuple[datetime, datetime]) -> None:
        self.checking = False
        self.decision = decision
        self.decision_window = window

    # -- ringing ------------------------------------------------------------
    def due(self, now: Optional[datetime] = None) -> List[Target]:
        """Alarms that should be ringing right now.

        Note the look-back. ``Alarm.next_occurrence`` only ever returns a
        moment strictly in the future, so a target even a fraction of a
        second old is invisible to it. Asking for targets as of
        ``now - grace`` is what lets this see an alarm whose time has just
        arrived, or arrived while the machine was asleep.

        Without that, the only alarms that ever rang were snow-aware ones
        on a snow morning -- those have a target_at pushed earlier than
        next_occurrence, so they sat in a real window. A plain alarm's
        target_at *is* next_occurrence, which is always in the future, so
        it was never due at any moment whatsoever.
        """
        now = now or datetime.now()
        grace = timedelta(minutes=max(1, self.settings.missed_alarm_grace_minutes))
        ringing = []
        # One second past the grace, because next_occurrence wants a moment
        # strictly after the one it is given: looking back exactly `grace`
        # would make the inclusive upper bound below unreachable.
        for target in self.targets(now - grace - timedelta(seconds=1)):
            if self._fired.get(target.alarm.id) == target.target_at:
                continue
            if target.target_at <= now <= target.target_at + grace:
                ringing.append(target)
        return ringing

    def snoozed_due(self, now: Optional[datetime] = None) -> List[str]:
        now = now or datetime.now()
        return [alarm_id for alarm_id, when in self._snoozes.items() if now >= when]

    def mark_fired(self, target: Target) -> None:
        self._fired[target.alarm.id] = target.target_at
        self._snoozes.pop(target.alarm.id, None)

    def snooze(self, alarm_id: str, minutes: int,
               now: Optional[datetime] = None) -> datetime:
        now = now or datetime.now()
        when = now + timedelta(minutes=max(1, minutes))
        self._snoozes[alarm_id] = when
        return when

    def clear_snooze(self, alarm_id: str) -> None:
        self._snoozes.pop(alarm_id, None)

    def snooze_until(self, alarm_id: str) -> Optional[datetime]:
        return self._snoozes.get(alarm_id)

    def forget_old_firings(self, now: Optional[datetime] = None) -> None:
        """Housekeeping so the fired map can't grow forever."""
        now = now or datetime.now()
        cutoff = now - timedelta(days=2)
        self._fired = {k: v for k, v in self._fired.items() if v >= cutoff}

    # -- a sentence for the status line -------------------------------------
    def status_line(self, now: Optional[datetime] = None) -> str:
        now = now or datetime.now()
        if not self.alarms.enabled_alarms():
            return "No alarms set"

        # The weather line is about the soonest alarm that actually cares.
        snow_target = None
        for target in self.targets(now):
            if target.alarm.snow_aware:
                snow_target = target
                break
        if snow_target is None:
            return "Snow checks off for every alarm"

        if self.decision is not None and \
                self._decision_applies(snow_target.normal_at, now):
            if self.decision.trigger:
                return "Snow day - %s rings %d min early" % (
                    snow_target.alarm.label, snow_target.minutes_earlier)
            if not self.decision.data_ok:
                return "Forecast unavailable - normal alarm stands"
            return "Clear overnight - normal alarm"

        first = self.first_check_at(now)
        if first is not None and now < first:
            return "Forecast check at %s" % _clock(first)
        return "Checking the forecast"


def fetch_span(window: Tuple[datetime, datetime],
               now: Optional[datetime] = None,
               minimum: int = 6, maximum: int = 48) -> Tuple[int, int]:
    """How many hours of forecast to ask for, either side of now.

    A fixed "18 back, 18 forward" is fine at 4am and wrong at 9am: the
    overnight window for tomorrow's alarm then ends beyond the data, and
    the rules get asked to judge hours nobody fetched. So size the request
    from the window itself, with an hour's slack at each end, clamped to
    what the provider will serve.
    """
    now = now or datetime.now()
    start, end = window
    past = int((now - start).total_seconds() // 3600) + 2
    ahead = int((end - now).total_seconds() // 3600) + 2
    return (max(minimum, min(maximum, past)),
            max(minimum, min(maximum, ahead)))


def _clock(when: datetime) -> str:
    hour = when.hour % 12 or 12
    return "%d:%02d %s" % (hour, when.minute, "am" if when.hour < 12 else "pm")
