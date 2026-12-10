"""
Countdown timer and stopwatch.

Both run off a monotonic clock, so changing the system time or coming back
from suspend can't make a running stopwatch jump backwards. The clock is
injectable, which is what makes these testable without sleeping.
"""

from __future__ import annotations

import time as _time
from typing import Callable, List, Optional

IDLE = "idle"
RUNNING = "running"
PAUSED = "paused"
FINISHED = "finished"

TIMER_PRESETS = (
    ("1 min", 60),
    ("3 min", 180),
    ("5 min", 300),
    ("10 min", 600),
    ("20 min", 1200),
    ("1 hour", 3600),
)


def format_duration(seconds: float, show_tenths: bool = False) -> str:
    """'5:00', '1:05:00', '0:05.3' - the way a phone shows it."""
    seconds = max(0.0, float(seconds))
    whole = int(seconds)
    hours, remainder = divmod(whole, 3600)
    minutes, secs = divmod(remainder, 60)
    if show_tenths:
        tenths = int((seconds - whole) * 10)
        if hours:
            return "%d:%02d:%02d.%d" % (hours, minutes, secs, tenths)
        return "%d:%02d.%d" % (minutes, secs, tenths)
    if hours:
        return "%d:%02d:%02d" % (hours, minutes, secs)
    return "%d:%02d" % (minutes, secs)


class Countdown:
    """A timer that counts down and then says so once."""

    def __init__(self, duration: float = 300.0,
                 clock: Optional[Callable[[], float]] = None):
        self.clock = clock or _time.monotonic
        self.duration = max(0.0, float(duration))
        self.state = IDLE
        self._started_at: Optional[float] = None
        self._remaining_when_paused: float = self.duration
        self._alerted = False

    # -- controls --------------------------------------------------------
    def set_duration(self, seconds: float) -> None:
        """Only allowed while idle - changing a running timer is a reset."""
        self.duration = max(0.0, float(seconds))
        if self.state in (IDLE, FINISHED):
            self.state = IDLE
            self._remaining_when_paused = self.duration
            self._alerted = False

    def start(self) -> None:
        if self.duration <= 0:
            return
        if self.state == RUNNING:
            return
        if self.state in (IDLE, FINISHED):
            self._remaining_when_paused = self.duration
            self._alerted = False
        self._started_at = self.clock()
        self.state = RUNNING

    def pause(self) -> None:
        if self.state != RUNNING:
            return
        self._remaining_when_paused = self.remaining()
        self._started_at = None
        self.state = PAUSED

    def resume(self) -> None:
        if self.state == PAUSED:
            self._started_at = self.clock()
            self.state = RUNNING

    def toggle(self) -> None:
        if self.state == RUNNING:
            self.pause()
        elif self.state == PAUSED:
            self.resume()
        else:
            self.start()

    def reset(self) -> None:
        self.state = IDLE
        self._started_at = None
        self._remaining_when_paused = self.duration
        self._alerted = False

    def add(self, seconds: float) -> None:
        """The '+1 min' button.

        While running, it extends the time left. On a timer that has already
        gone off it starts a fresh one of that length - which is what you
        want when the eggs need another minute. While idle or paused it just
        makes the set duration longer.
        """
        if self.state == RUNNING:
            self._remaining_when_paused = self.remaining() + seconds
            self._started_at = self.clock()
            self._alerted = False
        elif self.state == FINISHED:
            self.duration = max(0.0, float(seconds))
            self._remaining_when_paused = self.duration
            self._started_at = self.clock()
            self._alerted = False
            self.state = RUNNING
        else:
            self.set_duration(self.duration + seconds)

    # -- state -----------------------------------------------------------
    def remaining(self) -> float:
        if self.state == RUNNING and self._started_at is not None:
            left = self._remaining_when_paused - (self.clock() - self._started_at)
            return max(0.0, left)
        if self.state == FINISHED:
            return 0.0
        return max(0.0, self._remaining_when_paused)

    def progress(self) -> float:
        """0.0 at the start, 1.0 when done - for the ring around the dial."""
        if self.duration <= 0:
            return 0.0
        return min(1.0, max(0.0, 1.0 - self.remaining() / self.duration))

    @property
    def running(self) -> bool:
        return self.state == RUNNING

    def tick(self) -> bool:
        """Call once a frame. True exactly once, when the timer runs out."""
        if self.state == RUNNING and self.remaining() <= 0.0:
            self.state = FINISHED
            self._remaining_when_paused = 0.0
            if not self._alerted:
                self._alerted = True
                return True
        return False

    def text(self) -> str:
        return format_duration(self.remaining())


class Stopwatch:
    """Counts up, with laps."""

    MAX_LAPS = 200

    def __init__(self, clock: Optional[Callable[[], float]] = None):
        self.clock = clock or _time.monotonic
        self.state = IDLE
        self._started_at: Optional[float] = None
        self._accumulated = 0.0
        self.laps: List[float] = []

    def start(self) -> None:
        if self.state == RUNNING:
            return
        self._started_at = self.clock()
        self.state = RUNNING

    def stop(self) -> None:
        if self.state != RUNNING:
            return
        self._accumulated = self.elapsed()
        self._started_at = None
        self.state = PAUSED

    def toggle(self) -> None:
        if self.state == RUNNING:
            self.stop()
        else:
            self.start()

    def reset(self) -> None:
        self.state = IDLE
        self._started_at = None
        self._accumulated = 0.0
        self.laps = []

    def lap(self) -> Optional[float]:
        """Record a split. Returns the lap's own length."""
        if self.state != RUNNING:
            return None
        if len(self.laps) >= self.MAX_LAPS:
            return None
        total = self.elapsed()
        previous = sum(self.laps)
        this_lap = max(0.0, total - previous)
        self.laps.append(this_lap)
        return this_lap

    def elapsed(self) -> float:
        if self.state == RUNNING and self._started_at is not None:
            return self._accumulated + (self.clock() - self._started_at)
        return self._accumulated

    @property
    def running(self) -> bool:
        return self.state == RUNNING

    def text(self) -> str:
        return format_duration(self.elapsed(), show_tenths=True)

    def lap_rows(self) -> List[tuple]:
        """[(lap number, lap time, cumulative), ...] newest first."""
        rows = []
        cumulative = 0.0
        for index, length in enumerate(self.laps, start=1):
            cumulative += length
            rows.append((index, length, cumulative))
        return list(reversed(rows))

    def best_and_worst(self):
        """(fastest index, slowest index) once there are at least two laps."""
        if len(self.laps) < 2:
            return None, None
        fastest = min(range(len(self.laps)), key=lambda i: self.laps[i])
        slowest = max(range(len(self.laps)), key=lambda i: self.laps[i])
        return fastest + 1, slowest + 1
