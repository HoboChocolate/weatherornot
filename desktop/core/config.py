"""Settings, stored as JSON under ~/.config/weatherornot/."""

from __future__ import annotations

import json
import os
from dataclasses import asdict, dataclass, field, fields
from typing import Any, Dict, List, Optional

from .alarms import AlarmList
from .worldclock import DEFAULT_CLOCKS

APP_NAME = "weatherornot"
SCHEMA_VERSION = 2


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
    schema: int = SCHEMA_VERSION

    # --- where you are -----------------------------------------------------
    location_label: str = "Billings, Montana"
    latitude: float = 45.7833
    longitude: float = -108.5007

    # --- the alarms (list of dicts; see core.alarms.Alarm) ------------------
    alarms: List[Dict] = field(default_factory=lambda: AlarmList.default().to_list())

    # --- when to look ------------------------------------------------------
    window_start_hour: int = 20        # 8pm the evening before
    check_lead_minutes: int = 120
    recheck_every_minutes: int = 20

    # --- snow thresholds ---------------------------------------------------
    snow_threshold_inches: float = 0.4
    ice_triggers_alone: bool = True
    scale_with_severity: bool = True
    wake_early_on_data_failure: bool = False

    # --- look and feel -----------------------------------------------------
    theme: str = "system"              # system | light | dark
    twenty_four_hour: bool = False
    units: str = "imperial"            # imperial | metric
    animate_weather: bool = True

    # --- sound -------------------------------------------------------------
    # Seconds the alarm takes to climb from barely audible to full volume.
    # 0 means straight in. 30 is a kinder way to be woken and still reaches
    # full volume well before anyone could sleep through it.
    fade_in_seconds: int = 30

    # --- clock app ---------------------------------------------------------
    world_clocks: List[str] = field(default_factory=lambda: list(DEFAULT_CLOCKS))
    last_timer_seconds: int = 300
    timer_sound: str = "chime"

    # --- misc --------------------------------------------------------------
    provider: str = "open-meteo"
    missed_alarm_grace_minutes: int = 45
    volume: float = 0.6

    def to_json(self) -> str:
        return json.dumps(asdict(self), indent=2, sort_keys=True)

    # -- convenience -------------------------------------------------------
    def alarm_list(self) -> AlarmList:
        return AlarmList.from_list(self.alarms)

    def store_alarms(self, alarm_list: AlarmList) -> None:
        self.alarms = alarm_list.to_list()


def _migrate(raw: Dict[str, Any]) -> Dict[str, Any]:
    """Bring a version 1 config (single alarm) up to the current shape."""
    if raw.get("schema", 1) >= 2 or "alarms" in raw:
        return raw

    from .alarms import Alarm

    hour, minute = 6, 30
    try:
        parts = str(raw.get("normal_alarm", "06:30")).split(":")
        hour, minute = int(parts[0]), int(parts[1])
    except (ValueError, IndexError):
        pass

    migrated = Alarm(
        label="Work",
        hour=hour,
        minute=minute,
        days=list(raw.get("days", [0, 1, 2, 3, 4])),
        enabled=bool(raw.get("enabled", True)),
        snow_aware=True,
        early_offset_minutes=int(raw.get("early_offset_minutes", 30)),
        snooze_minutes=int(raw.get("snooze_minutes", 9)),
    )
    raw = dict(raw)
    raw["alarms"] = [migrated.to_dict()]
    raw["schema"] = SCHEMA_VERSION
    for gone in ("normal_alarm", "early_offset_minutes", "days", "enabled", "snooze_minutes"):
        raw.pop(gone, None)
    return raw


def load() -> Settings:
    path = config_path()
    if not os.path.exists(path):
        return Settings()
    try:
        with open(path, "r", encoding="utf-8") as handle:
            raw: Dict[str, Any] = json.load(handle)
    except (OSError, json.JSONDecodeError):
        return Settings()
    if not isinstance(raw, dict):
        return Settings()

    raw = _migrate(raw)
    known = {f.name for f in fields(Settings)}
    clean = {key: value for key, value in raw.items() if key in known}
    try:
        settings = Settings(**clean)
    except TypeError:
        return Settings()

    # An empty alarm list would leave the app with nothing to do.
    if not settings.alarms:
        settings.alarms = AlarmList.default().to_list()
    if settings.theme not in ("system", "light", "dark"):
        settings.theme = "system"
    from .alarmsound import FADE_CHOICES
    if settings.fade_in_seconds not in FADE_CHOICES:
        settings.fade_in_seconds = min(
            FADE_CHOICES, key=lambda choice: abs(choice - settings.fade_in_seconds))
    return settings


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
