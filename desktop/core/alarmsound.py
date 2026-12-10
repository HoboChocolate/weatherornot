"""
Making noise, with nothing to install.

The tone is generated into a temporary WAV with the standard library, then
handed to whichever player Linux Mint has (paplay on a stock install). No
sound file ships with the repo, so nothing can go missing.
"""

from __future__ import annotations

import array
import math
import os
import shutil
import subprocess
import tempfile
import threading
import wave
from typing import List, Optional

SAMPLE_RATE = 44100
PLAYERS = (
    ("paplay", []),
    ("aplay", ["-q"]),
    ("pw-play", []),
    ("ffplay", ["-nodisp", "-autoexit", "-loglevel", "quiet"]),
    ("mpv", ["--really-quiet", "--no-video"]),
    ("afplay", []),  # macOS, for anyone who tries it there
)


def _envelope(position: float, length: float, ramp: float = 0.01) -> float:
    """Fade each beep in and out so it doesn't click."""
    if position < ramp:
        return position / ramp
    if position > length - ramp:
        return max(0.0, (length - position) / ramp)
    return 1.0


def build_wav(path: str, pattern: Optional[List[tuple]] = None, volume: float = 0.6) -> str:
    """Write one cycle of the alarm pattern to ``path``.

    ``pattern`` is a list of (frequency_hz, seconds); a frequency of 0 is
    silence. The default is an insistent two-tone beep with a pause, which
    carries across a room without being a klaxon.
    """
    if pattern is None:
        pattern = [
            (880.0, 0.18), (0.0, 0.07),
            (1174.0, 0.18), (0.0, 0.07),
            (880.0, 0.18), (0.0, 0.07),
            (1174.0, 0.18), (0.0, 0.85),
        ]

    samples = array.array("h")
    for frequency, seconds in pattern:
        count = int(SAMPLE_RATE * seconds)
        if frequency <= 0:
            samples.extend([0] * count)
            continue
        step = 2.0 * math.pi * frequency / SAMPLE_RATE
        for index in range(count):
            position = index / SAMPLE_RATE
            level = math.sin(step * index) * _envelope(position, seconds) * volume
            samples.append(int(max(-1.0, min(1.0, level)) * 32767))

    with wave.open(path, "wb") as handle:
        handle.setnchannels(1)
        handle.setsampwidth(2)
        handle.setframerate(SAMPLE_RATE)
        handle.writeframes(samples.tobytes())
    return path


def find_player() -> Optional[tuple]:
    for name, args in PLAYERS:
        found = shutil.which(name)
        if found:
            return found, args
    return None


class Alarm:
    """Plays the alarm on a loop until stopped. Safe to start twice."""

    def __init__(self, volume: float = 0.6):
        self.volume = volume
        self._stop = threading.Event()
        self._thread: Optional[threading.Thread] = None
        self._wav: Optional[str] = None
        self._process: Optional[subprocess.Popen] = None
        self._fallback_bell = None  # set by the GUI so there's always *some* noise

    @property
    def ringing(self) -> bool:
        return self._thread is not None and self._thread.is_alive()

    def set_fallback_bell(self, callback) -> None:
        self._fallback_bell = callback

    def start(self) -> None:
        if self.ringing:
            return
        self._stop.clear()
        self._thread = threading.Thread(target=self._run, name="alarm", daemon=True)
        self._thread.start()

    def stop(self) -> None:
        self._stop.set()
        process = self._process
        if process and process.poll() is None:
            try:
                process.terminate()
            except OSError:
                pass
        self._process = None
        if self._wav and os.path.exists(self._wav):
            try:
                os.unlink(self._wav)
            except OSError:
                pass
        self._wav = None

    def _run(self) -> None:
        player = find_player()
        if player is None:
            self._bell_loop()
            return

        executable, args = player
        try:
            handle, self._wav = tempfile.mkstemp(prefix="weatherornot-", suffix=".wav")
            os.close(handle)
            build_wav(self._wav, volume=self.volume)
        except (OSError, ValueError):
            self._bell_loop()
            return

        while not self._stop.is_set():
            try:
                self._process = subprocess.Popen(
                    [executable] + args + [self._wav],
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                )
                while self._process.poll() is None:
                    if self._stop.wait(0.1):
                        break
            except OSError:
                self._bell_loop()
                return

    def _bell_loop(self) -> None:
        """No audio player available - fall back to the toolkit bell."""
        while not self._stop.is_set():
            if self._fallback_bell:
                try:
                    self._fallback_bell()
                except Exception:
                    return
            else:
                try:
                    print("\a", end="", flush=True)
                except OSError:
                    return
            self._stop.wait(1.0)
