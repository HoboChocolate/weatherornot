"""Settings, stored as JSON under ~/.config/weatherornot/."""

from __future__ import annotations

import json
import os
from dataclasses import asdict, dataclass, field, fields
from typing import Any, Dict, Optional

APP_NAME = "weatherornot"


def config_dir() -> str:
    base = os.environ.get("XDG_CONFIG_HOME") or os.path.join(
        os.path.expanduser("~"), ".config"
    )
    return os.path.join(base, APP_NAME)


def config_path() -> str:
    return os.path.join(config_dir(), "config.json")


def log_path() -> str:
    return os.path.join(config_dir(), "decisions.log")


@dataclass
class Settings:
    # --- the alarm ---------------------------------------------------------
    normal_alarm: str = "06:30"       # 24h HH:MM - when you'd get up anyway
    early_offset_minutes: int = 30    # how much earlier on a snow day
    days: list = field(default_factory=lambda: [0, 1, 2, 3, 4])  # Mon-Fri
    enabled: bool = True

    # --- where you are -----------------------------------------------------
    location_label: str = "Billings, Montana"
    latitude: float = 45.7833
    longitude: float = -108.5007

    # --- when to look ------------------------------------------------------
    # Start of the overnight window, as an hour of the previous evening.
    window_start_hour: int = 20        # 8pm
    # Check this many minutes before the early alarm, then re-check until it.
    check_lead_minutes: int = 120
    recheck_every_minutes: int = 20

    # --- thresholds --------------------------------------------------------
    snow_threshold_inches: float = 0.4
    ice_triggers_alone: bool = True
    scale_with_severity: bool = True
    wake_early_on_data_failure: bool = False

    # --- misc --------------------------------------------------------------
    provider: str = "open-meteo"
    units: str = "imperial"           # imperial | metric (display only)
    snooze_minutes: int = 9
    missed_alarm_grace_minutes: int = 45  # still ring after a laptop suspend

    def to_json(self) -> str:
        return json.dumps(asdict(self), indent=2, sort_keys=True)


def load() -> Settings:
    path = config_path()
    if not os.path.exists(path):
        return Settings()
    try:
        with open(path, "r", encoding="utf-8") as handle:
            raw: Dict[str, Any] = json.load(handle)
    except (OSError, json.JSONDecodeError):
        return Settings()

    known = {f.name for f in fields(Settings)}
    clean = {key: value for key, value in raw.items() if key in known}
    try:
        return Settings(**clean)
    except TypeError:
        return Settings()


def save(settings: Settings) -> Optional[str]:
    """Write settings out. Returns an error string, or None on success."""
    try:
        os.makedirs(config_dir(), exist_ok=True)
        temporary = config_path() + ".tmp"
        with open(temporary, "w", encoding="utf-8") as handle:
            handle.write(settings.to_json())
        os.replace(temporary, config_path())
        return None
    except OSError as exc:
        return str(exc)
