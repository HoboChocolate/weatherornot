"""Tests for Weather Or Not.

Run them all with ``./weatherornot.py --selftest``, or one module at a time
with ``python3 -m unittest tests.test_alarms``.
"""

from __future__ import annotations

import unittest

MODULES = (
    "tests.test_decide",
    "tests.test_alarms",
    "tests.test_timers",
    "tests.test_engine",
    "tests.test_moon",
    "tests.test_sound",
    "tests.test_ui",        # builds the whole interface against a fake tkinter
)


def all_suites() -> unittest.TestSuite:
    loader = unittest.TestLoader()
    suite = unittest.TestSuite()
    for name in MODULES:
        module = __import__(name, fromlist=["suite"])
        if hasattr(module, "suite"):
            suite.addTest(module.suite())
        else:
            suite.addTest(loader.loadTestsFromModule(module))
    return suite


def run_all(verbosity: int = 2) -> int:
    result = unittest.TextTestRunner(verbosity=verbosity).run(all_suites())
    return 0 if result.wasSuccessful() else 1
