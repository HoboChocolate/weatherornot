"""Tests for the tone generator, the fade-in, and the alarm's lifecycle."""

from __future__ import annotations

import array
import math
import os
import sys
import tempfile
import time
import unittest
import wave

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from core import alarmsound as sound


def read(path):
    with wave.open(path) as handle:
        frames = handle.readframes(handle.getnframes())
        rate = handle.getframerate()
        channels = handle.getnchannels()
        width = handle.getsampwidth()
    return array.array("h", frames), rate, channels, width


def peak(samples) -> int:
    return max(abs(value) for value in samples) if samples else 0


class Tones(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.mkdtemp()

    def path(self, name="t.wav"):
        return os.path.join(self.folder, name)

    def test_every_listed_tone_exists(self):
        for key in sound.TONE_ORDER:
            self.assertIn(key, sound.TONES)
            self.assertTrue(sound.tone_label(key))
            self.assertTrue(sound.tone_note(key))

    def test_each_tone_renders_a_playable_wav(self):
        for key in sound.TONE_ORDER:
            with self.subTest(key):
                samples, rate, channels, width = read(
                    sound.build_wav(self.path(key + ".wav"), tone=key))
                self.assertEqual((rate, channels, width), (44100, 1, 2))
                self.assertGreater(len(samples) / rate, 0.5)
                self.assertLess(len(samples) / rate, 5.0)
                self.assertGreater(peak(samples), 1000)

    def test_tones_actually_differ(self):
        lengths = set()
        for key in sound.TONE_ORDER:
            samples, rate, _c, _w = read(
                sound.build_wav(self.path(key + ".wav"), tone=key))
            lengths.add(round(len(samples) / rate, 2))
        self.assertGreaterEqual(len(lengths), 4)

    def test_volume_scales_the_peak(self):
        quiet = read(sound.build_wav(self.path("q.wav"), volume=0.2))[0]
        loud = read(sound.build_wav(self.path("l.wav"), volume=0.9))[0]
        self.assertLess(peak(quiet), peak(loud))
        self.assertAlmostEqual(peak(quiet) / peak(loud), 0.2 / 0.9, delta=0.02)

    def test_an_unknown_tone_falls_back_rather_than_failing(self):
        samples = read(sound.build_wav(self.path("x.wav"), tone="banjo"))[0]
        self.assertGreater(peak(samples), 1000)

    def test_no_clipping_at_full_volume(self):
        samples = read(sound.build_wav(self.path("f.wav"), volume=1.0))[0]
        self.assertLessEqual(peak(samples), 32767)


class FadeIn(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.mkdtemp()
        self.path = os.path.join(self.folder, "fade.wav")

    def segments(self, seconds=30, volume=0.6, tone="chime"):
        _path, repeats = sound.build_fade_wav(self.path, seconds=seconds,
                                              volume=volume, tone=tone)
        samples, rate, _c, _w = read(self.path)
        size = len(samples) // repeats
        return [samples[i * size:(i + 1) * size] for i in range(repeats)], rate

    def test_it_starts_quiet_and_ends_at_full(self):
        parts, _rate = self.segments(volume=0.6)
        self.assertLess(peak(parts[0]), 0.6 * 32767 * 0.15)
        self.assertAlmostEqual(peak(parts[-1]) / 32767.0, 0.6, delta=0.02)

    def test_every_step_is_louder_than_the_last(self):
        parts, _rate = self.segments()
        peaks = [peak(part) for part in parts]
        for earlier, later in zip(peaks, peaks[1:]):
            self.assertGreater(later, earlier)

    def test_the_climb_is_even_in_decibels(self):
        """A linear ramp sounds like nothing then a jump; this should not."""
        parts, _rate = self.segments()
        decibels = [20 * math.log10(max(peak(part), 1) / 32767.0)
                    for part in parts]
        steps = [b - a for a, b in zip(decibels, decibels[1:])]
        spread = max(steps) - min(steps)
        self.assertLess(spread, 0.5)

    def test_it_lasts_about_as_long_as_asked(self):
        for seconds in (15, 30, 60):
            sound.build_fade_wav(self.path, seconds=seconds, volume=0.6)
            samples, rate, _c, _w = read(self.path)
            self.assertAlmostEqual(len(samples) / rate, seconds, delta=2.5)

    def test_it_is_quick_enough_not_to_delay_an_alarm(self):
        started = time.time()
        sound.build_fade_wav(self.path, seconds=60, volume=0.6)
        self.assertLess(time.time() - started, 2.0)

    def test_a_short_fade_still_produces_a_climb(self):
        parts, _rate = self.segments(seconds=5)
        self.assertGreaterEqual(len(parts), 2)
        self.assertLess(peak(parts[0]), peak(parts[-1]))

    def test_fade_choices_are_sensible(self):
        self.assertIn(0, sound.FADE_CHOICES)
        self.assertEqual(sound.fade_label(0), "Off")
        self.assertEqual(sound.fade_label(30), "30s")


class AlarmLifecycle(unittest.TestCase):
    def setUp(self):
        self.alarm = sound.Alarm(volume=0.4, tone="beep")

    def tearDown(self):
        self.alarm.stop()

    def test_start_and_stop(self):
        self.assertFalse(self.alarm.ringing)
        self.alarm.start()
        self.assertTrue(self.alarm.ringing)
        self.alarm.stop()
        self.assertFalse(self.alarm.ringing)

    def test_it_can_restart_straight_away(self):
        """A snoozed alarm comes back within seconds and must not be silent."""
        self.alarm.start()
        time.sleep(0.15)
        self.alarm.stop()
        self.alarm.start()
        self.assertTrue(self.alarm.ringing)

    def test_temporary_files_are_cleaned_up(self):
        if sound.find_player() is None:
            self.skipTest("no audio player here; the bell fallback writes no files")
        self.alarm.start()
        time.sleep(0.2)
        made = list(self.alarm._files)
        self.alarm.stop()
        self.assertTrue(made)
        for path in made:
            self.assertFalse(os.path.exists(path))

    def test_fast_cycling_does_not_wedge_it(self):
        for _ in range(8):
            self.alarm.start()
            self.alarm.stop()
        self.assertFalse(self.alarm.ringing)

    def test_configure_changes_the_next_ring(self):
        self.alarm.configure(tone="bells", volume=0.9, fade_seconds=15)
        self.assertEqual(self.alarm.tone, "bells")
        self.assertAlmostEqual(self.alarm.volume, 0.9)
        self.assertEqual(self.alarm.fade_seconds, 15)

    def test_configure_rejects_an_unknown_tone(self):
        self.alarm.configure(tone="kazoo")
        self.assertEqual(self.alarm.tone, sound.DEFAULT_TONE)

    def test_volume_is_clamped(self):
        self.alarm.configure(volume=5.0)
        self.assertEqual(self.alarm.volume, 1.0)
        self.alarm.configure(volume=-1.0)
        self.assertEqual(self.alarm.volume, 0.0)

    def test_fade_can_be_skipped_for_one_ring(self):
        self.alarm.configure(fade_seconds=30)
        self.alarm.start(fade=False)
        self.assertTrue(self.alarm.ringing)
        self.assertEqual(self.alarm.fade_seconds, 30)   # setting is untouched

    def test_double_stop_is_harmless(self):
        self.alarm.start()
        self.alarm.stop()
        self.alarm.stop()
        self.assertFalse(self.alarm.ringing)


def suite():
    loader = unittest.TestLoader()
    return unittest.TestSuite([
        loader.loadTestsFromTestCase(Tones),
        loader.loadTestsFromTestCase(FadeIn),
        loader.loadTestsFromTestCase(AlarmLifecycle),
    ])


if __name__ == "__main__":
    unittest.TextTestRunner(verbosity=2).run(suite())
