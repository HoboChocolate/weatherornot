"""
Making noise, with nothing to install.

Tones are generated into temporary WAV files with the standard library and
handed to whichever player Linux Mint has, so no sound file ships with the
repo and nothing can go missing.

Fade-in works by building a second, longer WAV in which each repeat of the
pattern is a step louder, then playing that once before the full-volume
loop starts. Doing it in the file means no dependence on a player that can
be told to change its volume mid-stream - and nothing to leave the system
volume turned down afterwards.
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
from typing import Dict, List, Optional, Tuple

SAMPLE_RATE = 44100
PLAYERS = (
    ("paplay", []),
    ("aplay", ["-q"]),
    ("pw-play", []),
    ("ffplay", ["-nodisp", "-autoexit", "-loglevel", "quiet"]),
    ("mpv", ["--really-quiet", "--no-video"]),
    ("afplay", []),  # macOS, for anyone who tries it there
)

# Where a fade starts, as a fraction of full volume. Quiet enough to surface
# from rather than be jolted by, loud enough to actually hear in a cold room.
FADE_FLOOR = 0.05
FADE_CHOICES = (0, 15, 30, 60)      # seconds; 0 means straight in at full


# --------------------------------------------------------------------------
# Tones
#
# Each is a list of (frequency in Hz, seconds); a frequency of 0 is silence.
# They are meant to be told apart from the next room, so they differ in
# rhythm as much as in pitch.
# --------------------------------------------------------------------------

TONES: Dict[str, dict] = {
    "chime": {
        "label": "Chime",
        "note": "Two tones, insistent",
        "pattern": [(880.0, 0.18), (0.0, 0.07), (1174.7, 0.18), (0.0, 0.07),
                    (880.0, 0.18), (0.0, 0.07), (1174.7, 0.18), (0.0, 0.85)],
    },
    "beep": {
        "label": "Beep",
        "note": "Classic digital clock",
        "pattern": [(1046.5, 0.10), (0.0, 0.10)] * 4 + [(0.0, 0.70)],
    },
    "bells": {
        "label": "Bells",
        "note": "Falling three-note phrase",
        "pattern": [(1318.5, 0.30), (0.0, 0.05), (1046.5, 0.30), (0.0, 0.05),
                    (880.0, 0.45), (0.0, 0.90)],
    },
    "pulse": {
        "label": "Pulse",
        "note": "Low and urgent",
        "pattern": [(440.0, 0.14), (466.2, 0.14)] * 3 + [(0.0, 0.60)],
    },
    "sunrise": {
        "label": "Sunrise",
        "note": "Gentle, climbing - best with a fade",
        "pattern": [(523.3, 0.26), (659.3, 0.26), (784.0, 0.26),
                    (1046.5, 0.40), (0.0, 1.30)],
    },
}
DEFAULT_TONE = "chime"
TONE_ORDER: Tuple[str, ...] = ("chime", "beep", "bells", "pulse", "sunrise")


def tone_label(key: str) -> str:
    return TONES.get(key, TONES[DEFAULT_TONE])["label"]


def tone_note(key: str) -> str:
    return TONES.get(key, TONES[DEFAULT_TONE])["note"]


def pattern_for(key: str) -> List[Tuple[float, float]]:
    return TONES.get(key, TONES[DEFAULT_TONE])["pattern"]


def fade_label(seconds: int) -> str:
    return "Off" if not seconds else "%ds" % seconds


# --------------------------------------------------------------------------
# Rendering
# --------------------------------------------------------------------------

def _envelope(position: float, length: float, ramp: float = 0.01) -> float:
    """Fade each note in and out a hair, so it doesn't click."""
    if position < ramp:
        return position / ramp
    if position > length - ramp:
        return max(0.0, (length - position) / ramp)
    return 1.0


def render_cycle(pattern: List[Tuple[float, float]]) -> array.array:
    """One pass of a pattern at full scale, as 16-bit samples."""
    samples = array.array("h")
    for frequency, seconds in pattern:
        count = int(SAMPLE_RATE * seconds)
        if frequency <= 0:
            samples.extend([0] * count)
            continue
        step = 2.0 * math.pi * frequency / SAMPLE_RATE
        for index in range(count):
            position = index / SAMPLE_RATE
            level = math.sin(step * index) * _envelope(position, seconds)
            samples.append(int(max(-1.0, min(1.0, level)) * 32767))
    return samples


def _write(path: str, samples: array.array) -> str:
    with wave.open(path, "wb") as handle:
        handle.setnchannels(1)
        handle.setsampwidth(2)
        handle.setframerate(SAMPLE_RATE)
        handle.writeframes(samples.tobytes())
    return path


def _scaled(base: array.array, factor: float) -> array.array:
    return array.array("h", [int(value * factor) for value in base])


def build_wav(path: str, pattern: Optional[List[Tuple[float, float]]] = None,
              volume: float = 0.6, tone: str = DEFAULT_TONE) -> str:
    """Write one cycle of a tone at a fixed volume."""
    if pattern is None:
        pattern = pattern_for(tone)
    return _write(path, _scaled(render_cycle(pattern), max(0.0, min(1.0, volume))))


def build_fade_wav(path: str, seconds: float, volume: float = 0.6,
                   tone: str = DEFAULT_TONE,
                   pattern: Optional[List[Tuple[float, float]]] = None,
                   floor: float = FADE_FLOOR) -> Tuple[str, int]:
    """Write a run of the tone that climbs from barely audible to full.

    One step per repeat of the pattern, and the climb is exponential rather
    than linear - equal steps in decibels, which is what the ear hears as an
    even rise. Returns (path, how many repeats it holds).
    """
    if pattern is None:
        pattern = pattern_for(tone)
    base = render_cycle(pattern)
    cycle_seconds = max(0.05, len(base) / float(SAMPLE_RATE))
    repeats = max(1, int(round(seconds / cycle_seconds)))
    volume = max(0.0, min(1.0, volume))
    floor = max(0.005, min(0.9, floor))

    samples = array.array("h")
    for index in range(repeats):
        progress = (index + 1) / float(repeats)      # ends at full volume
        factor = volume * (floor ** (1.0 - progress))
        samples.extend(_scaled(base, factor))
    _write(path, samples)
    return path, repeats


def _end(process: Optional[subprocess.Popen]) -> None:
    """Stop a player and reap it, so it can't be left as a zombie.

    ``terminate`` only sends the signal; without the ``wait`` the finished
    process sticks around in the table. One alarm a day for a year is a lot
    of zombies.
    """
    if process is None or process.poll() is not None:
        return
    try:
        process.terminate()
        process.wait(timeout=1.0)
    except subprocess.TimeoutExpired:
        try:
            process.kill()
            process.wait(timeout=0.5)
        except Exception:
            pass
    except OSError:
        pass


def find_player() -> Optional[tuple]:
    for name, args in PLAYERS:
        found = shutil.which(name)
        if found:
            return found, args
    return None


# --------------------------------------------------------------------------
# The alarm itself
# --------------------------------------------------------------------------

class Alarm:
    """Plays a tone on a loop until stopped. Safe to start and stop fast.

    ``ringing`` tracks an explicit flag rather than whether the worker thread
    happens to still be alive: a thread that is winding down must not stop
    the next alarm from starting, which is exactly what happens when an
    alarm is snoozed and comes straight back.
    """

    def __init__(self, volume: float = 0.6, tone: str = DEFAULT_TONE,
                 fade_seconds: int = 0):
        self.volume = volume
        self.tone = tone if tone in TONES else DEFAULT_TONE
        self.fade_seconds = max(0, int(fade_seconds))
        self._stop = threading.Event()
        self._thread: Optional[threading.Thread] = None
        self._files: List[str] = []
        self._process: Optional[subprocess.Popen] = None
        self._active = False
        self._fallback_bell = None  # set by the GUI so there is always a noise

    @property
    def ringing(self) -> bool:
        return self._active

    def set_fallback_bell(self, callback) -> None:
        self._fallback_bell = callback

    def configure(self, volume: Optional[float] = None,
                  tone: Optional[str] = None,
                  fade_seconds: Optional[int] = None) -> None:
        """Set up the next ring. Does not disturb one already playing."""
        if volume is not None:
            self.volume = max(0.0, min(1.0, float(volume)))
        if tone is not None:
            self.tone = tone if tone in TONES else DEFAULT_TONE
        if fade_seconds is not None:
            self.fade_seconds = max(0, int(fade_seconds))

    def start(self, fade: Optional[bool] = None) -> None:
        """Begin ringing. ``fade`` overrides the configured fade for one ring."""
        if self._active:
            return
        self.stop()                       # let any previous run finish first
        self._active = True
        self._stop.clear()
        use_fade = self.fade_seconds if (fade is None or fade) else 0
        self._thread = threading.Thread(target=self._run, args=(use_fade,),
                                        name="alarm", daemon=True)
        self._thread.start()

    def stop(self) -> None:
        self._active = False
        self._stop.set()

        process = self._process
        self._process = None
        _end(process)

        thread = self._thread
        self._thread = None
        if thread is not None and thread is not threading.current_thread():
            thread.join(timeout=1.5)

        for path in self._files:
            if path and os.path.exists(path):
                try:
                    os.unlink(path)
                except OSError:
                    pass
        self._files = []

    # -- the worker --------------------------------------------------------
    def _temp_wav(self) -> str:
        handle, path = tempfile.mkstemp(prefix="weatherornot-", suffix=".wav")
        os.close(handle)
        self._files.append(path)
        return path

    def _run(self, fade_seconds: int) -> None:
        player = find_player()
        if player is None:
            self._bell_loop()
            return

        executable, args = player
        pattern = pattern_for(self.tone)
        try:
            loop_wav = build_wav(self._temp_wav(), pattern, self.volume)
            fade_wav = None
            if fade_seconds > 0:
                fade_wav, _repeats = build_fade_wav(
                    self._temp_wav(), fade_seconds, self.volume,
                    pattern=pattern)
        except (OSError, ValueError, MemoryError):
            self._bell_loop()
            return

        queue = ([fade_wav] if fade_wav else []) + [loop_wav]
        index = 0
        while not self._stop.is_set():
            path = queue[min(index, len(queue) - 1)]
            index += 1
            try:
                process = subprocess.Popen(
                    [executable] + args + [path],
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                )
                self._process = process
                while process.poll() is None:
                    if self._stop.wait(0.1):
                        break
                if self._stop.is_set():
                    # Reap it here too: whoever called stop() may have read
                    # self._process before this loop ever set it.
                    _end(process)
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
