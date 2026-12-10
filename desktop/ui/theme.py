"""
Colours and fonts.

Two palettes, light and dark, plus a best-effort read of the desktop's own
preference. The colours are deliberately cool - it's a snow app - and the
contrast ratios on text against background are kept above 4.5:1 so the
5am version of you can still read it.
"""

from __future__ import annotations

import subprocess
from dataclasses import dataclass, field
from typing import Dict, List, Tuple


@dataclass(frozen=True)
class Palette:
    name: str

    bg: str              # window background
    surface: str         # cards
    surface_alt: str     # pressed cards, inset rows
    divider: str

    text: str
    text_dim: str
    text_faint: str

    accent: str          # the ice blue everything important uses
    accent_dim: str
    accent_text: str     # text that sits on top of accent

    success: str
    warning: str
    danger: str

    nav_bg: str
    nav_inactive: str

    switch_off: str
    shadow: str

    sky_top: str         # weather picture backdrop
    sky_bottom: str
    sun: str
    moon: str
    cloud: str
    cloud_dark: str
    snow: str
    rain: str
    ice: str
    ground: str

    @property
    def is_dark(self) -> bool:
        return self.name == "dark"


DARK = Palette(
    name="dark",
    bg="#0E1419",
    surface="#171F26",
    surface_alt="#202B34",
    divider="#26323B",
    text="#F2F6F8",
    text_dim="#9AA8B2",
    text_faint="#5E6B75",
    accent="#4FB3F0",
    accent_dim="#2A6E97",
    accent_text="#06131C",
    success="#4ED6A3",
    warning="#F0B64F",
    danger="#F0674F",
    nav_bg="#121A20",
    nav_inactive="#5E6B75",
    switch_off="#333F49",
    shadow="#070B0E",
    sky_top="#101F2E",
    sky_bottom="#1D3347",
    sun="#FFCC4D",
    moon="#E8EEF2",
    cloud="#4A5C6B",
    cloud_dark="#36454F",
    snow="#EAF4FB",
    rain="#6FB6DE",
    ice="#9FE0F0",
    ground="#223240",
)

LIGHT = Palette(
    name="light",
    bg="#F1F5F9",
    surface="#FFFFFF",
    surface_alt="#E8EFF5",
    divider="#D9E2EA",
    text="#14212B",
    text_dim="#566876",
    text_faint="#8A9AA6",
    accent="#13689C",
    accent_dim="#9CCBE8",
    accent_text="#FFFFFF",
    success="#0F8F63",
    warning="#B9770B",
    danger="#C33B24",
    nav_bg="#FFFFFF",
    nav_inactive="#8A9AA6",
    switch_off="#C8D4DD",
    shadow="#C3CFD9",
    sky_top="#8FC6EC",
    sky_bottom="#CFE6F6",
    sun="#F5A623",
    moon="#7E8FA0",
    cloud="#FFFFFF",
    cloud_dark="#D3E0EA",
    snow="#FFFFFF",
    rain="#3D8FC4",
    ice="#5FC3DC",
    ground="#E3EDF4",
)

THEMES: Dict[str, Palette] = {"dark": DARK, "light": LIGHT}


def detect_system(default: str = "dark") -> str:
    """Ask the desktop whether it is in dark mode. Falls back to ``default``.

    Cinnamon, GNOME and most GTK desktops answer one of these. If none of
    them do (or gsettings isn't there at all) we pick dark, which is the
    kinder choice for something you look at in the middle of the night.
    """
    probes: Tuple[Tuple[str, ...], ...] = (
        ("gsettings", "get", "org.gnome.desktop.interface", "color-scheme"),
        ("gsettings", "get", "org.cinnamon.desktop.interface", "gtk-theme"),
        ("gsettings", "get", "org.gnome.desktop.interface", "gtk-theme"),
    )
    for command in probes:
        try:
            output = subprocess.run(
                command, capture_output=True, text=True, timeout=2.0
            ).stdout.strip().strip("'\"").lower()
        except (OSError, subprocess.SubprocessError):
            continue
        if not output or output == "nil":
            continue
        if "dark" in output:
            return "dark"
        if "light" in output or "default" in output:
            return "light"
    return default


def resolve(choice: str) -> Palette:
    """'system' | 'light' | 'dark'  ->  a Palette."""
    if choice == "system":
        choice = detect_system()
    return THEMES.get(choice, DARK)


# --------------------------------------------------------------------------
# Fonts
# --------------------------------------------------------------------------

FAMILY_CANDIDATES: List[str] = [
    "Inter", "Ubuntu", "Noto Sans", "Cantarell", "DejaVu Sans",
    "Liberation Sans", "Helvetica", "Arial",
]
MONO_CANDIDATES: List[str] = [
    "Ubuntu Mono", "DejaVu Sans Mono", "Liberation Mono", "Courier New",
]


@dataclass
class Fonts:
    """Named font tuples, resolved against what's actually installed."""

    family: str = "DejaVu Sans"
    mono: str = "DejaVu Sans Mono"

    def display(self, size: int = 56) -> tuple:
        return (self.family, size, "normal")

    def clock(self, size: int = 64) -> tuple:
        return (self.family, size, "normal")

    def title(self, size: int = 20) -> tuple:
        return (self.family, size, "bold")

    def heading(self, size: int = 15) -> tuple:
        return (self.family, size, "bold")

    def body(self, size: int = 12) -> tuple:
        return (self.family, size, "normal")

    def small(self, size: int = 10) -> tuple:
        return (self.family, size, "normal")

    def tiny(self, size: int = 9) -> tuple:
        return (self.family, size, "normal")

    def numeric(self, size: int = 15) -> tuple:
        return (self.mono, size, "normal")


def pick_fonts(root) -> Fonts:
    """Choose the nicest installed family. Needs a live Tk root."""
    try:
        from tkinter import font as tkfont
        available = {name.lower() for name in tkfont.families(root)}
    except Exception:
        return Fonts()

    def first(candidates: List[str], fallback: str) -> str:
        for name in candidates:
            if name.lower() in available:
                return name
        return fallback

    return Fonts(
        family=first(FAMILY_CANDIDATES, "DejaVu Sans"),
        mono=first(MONO_CANDIDATES, "DejaVu Sans Mono"),
    )


# --------------------------------------------------------------------------
# Colour maths - used for pressed states and gradients
# --------------------------------------------------------------------------

def _clamp(value: int) -> int:
    return max(0, min(255, value))


def to_rgb(colour: str) -> Tuple[int, int, int]:
    colour = colour.lstrip("#")
    if len(colour) == 3:
        colour = "".join(c * 2 for c in colour)
    return (int(colour[0:2], 16), int(colour[2:4], 16), int(colour[4:6], 16))


def to_hex(rgb: Tuple[int, int, int]) -> str:
    return "#%02x%02x%02x" % tuple(_clamp(int(round(c))) for c in rgb)


def mix(first: str, second: str, amount: float = 0.5) -> str:
    """Blend two colours. ``amount`` is how much of ``second`` to use."""
    amount = max(0.0, min(1.0, amount))
    a, b = to_rgb(first), to_rgb(second)
    return to_hex(tuple(a[i] + (b[i] - a[i]) * amount for i in range(3)))


def lighten(colour: str, amount: float = 0.12) -> str:
    return mix(colour, "#ffffff", amount)


def darken(colour: str, amount: float = 0.12) -> str:
    return mix(colour, "#000000", amount)


def pressed(colour: str, palette: Palette) -> str:
    """A visibly different shade for the moment a finger is down."""
    return darken(colour, 0.18) if not palette.is_dark else lighten(colour, 0.16)


def gradient_steps(top: str, bottom: str, steps: int) -> List[str]:
    """Colours for a faked vertical gradient, drawn as stacked lines."""
    steps = max(1, steps)
    return [mix(top, bottom, i / float(steps - 1) if steps > 1 else 0.0)
            for i in range(steps)]


@dataclass
class Style:
    """Palette plus fonts, passed to every widget as one object."""

    palette: Palette = field(default_factory=lambda: DARK)
    fonts: Fonts = field(default_factory=Fonts)
    scale: float = 1.0

    @property
    def p(self) -> Palette:
        return self.palette

    @property
    def f(self) -> Fonts:
        return self.fonts

    def px(self, value: float) -> int:
        """Scale a pixel measurement, for larger or smaller screens."""
        return int(round(value * self.scale))
