"""
The little weather picture at the bottom of the alarm screen.

Drawn with canvas primitives and animated by moving items rather than
redrawing the scene, so it costs almost nothing while it sits there. Sun,
moon, stars, clouds, rain, snow, freezing rain and a thunderhead - matched
to the WMO code the forecast reports.
"""

from __future__ import annotations

import random
from datetime import datetime
from typing import Dict, List, Optional

from core import moon

from .theme import Style, gradient_steps, mix
from .widgets import Control, round_rect

SNOW_COUNT = 26
RAIN_COUNT = 22
ICE_COUNT = 20
STAR_COUNT = 14
FRAME_MS = 60
MOON_BADGE_RADIUS = 13
MIN_VISIBLE_SLIVER = 0.07


class WeatherArt(Control):
    """A small animated scene showing what it's doing outside."""

    def __init__(self, parent, style: Style, width: int = 360, height: int = 118,
                 animate: bool = True, bg: Optional[str] = None, **kw):
        super().__init__(parent, style, width, height, bg=bg or "surface", **kw)
        self.art = "unknown"
        self.is_day = True
        self.caption = ""
        self.temperature = ""
        self.detail = ""
        self.animating = animate
        self.show_moon = True
        self.moon_at: Optional[datetime] = None   # overridable, for tests
        self._particles: List[Dict] = []
        self._running = False
        self._random = random.Random(20261210)
        self.redraw()

    # -- public ----------------------------------------------------------
    def set_conditions(self, art: str, is_day: bool, temperature: str = "",
                       caption: str = "", detail: str = "") -> None:
        self.art = art or "unknown"
        self.is_day = bool(is_day)
        self.temperature = temperature
        self.caption = caption
        self.detail = detail
        self.redraw()
        self.start()

    def set_animate(self, animate: bool) -> None:
        self.animating = bool(animate)
        if animate:
            self.start()

    def start(self) -> None:
        if self._running or not self.animating:
            return
        self._running = True
        self._tick()

    def stop(self) -> None:
        self._running = False

    # -- scene -------------------------------------------------------------
    def redraw(self) -> None:
        self.delete("all")
        self._particles = []
        if self.w <= 2 or self.h <= 2:
            return
        p = self.style.p

        self._draw_sky()
        self._draw_ground()

        art = self.art
        if art in ("clear", "partly"):
            self._draw_luminary()
        if art == "partly":
            self._draw_cloud(self.w * 0.58, self.h * 0.40, self.h * 0.26, p.cloud)
        elif art in ("cloudy", "fog"):
            self._draw_cloud(self.w * 0.30, self.h * 0.38, self.h * 0.24, p.cloud_dark)
            self._draw_cloud(self.w * 0.52, self.h * 0.32, self.h * 0.30, p.cloud)
            if art == "fog":
                self._draw_fog()
        elif art in ("rain", "drizzle"):
            self._draw_cloud(self.w * 0.44, self.h * 0.30, self.h * 0.28, p.cloud_dark)
            self._seed_particles("rain", RAIN_COUNT if art == "rain" else 14)
        elif art == "snow":
            self._draw_cloud(self.w * 0.44, self.h * 0.28, self.h * 0.28, p.cloud)
            self._seed_particles("snow", SNOW_COUNT)
            self._draw_snow_mound()
        elif art == "ice":
            self._draw_cloud(self.w * 0.44, self.h * 0.28, self.h * 0.28, p.cloud_dark)
            self._seed_particles("ice", ICE_COUNT)
            self._draw_glaze()
        elif art == "thunder":
            self._draw_cloud(self.w * 0.44, self.h * 0.30, self.h * 0.30, p.cloud_dark)
            self._draw_bolt()
            self._seed_particles("rain", 14)
        elif art == "unknown":
            self._draw_cloud(self.w * 0.44, self.h * 0.38, self.h * 0.24, p.cloud_dark)

        if self.show_moon:
            self._draw_moon_badge()
        self._draw_readout()

    def _draw_sky(self) -> None:
        p = self.style.p
        top = p.sky_top if not self.is_day else mix(p.sky_top, p.sky_bottom, 0.0)
        bottom = p.sky_bottom
        if self.is_day and p.is_dark:
            top = mix(p.sky_top, "#2E5A80", 0.5)
        if not self.is_day and not p.is_dark:
            top, bottom = "#3A4F67", "#6A8198"
        bands = max(8, min(40, self.h // 3))
        colours = gradient_steps(top, bottom, bands)
        band_height = self.h / float(bands)
        for index, colour in enumerate(colours):
            self.create_rectangle(0, index * band_height, self.w,
                                  (index + 1) * band_height + 1,
                                  fill=colour, outline=colour)
        if not self.is_day and self.art in ("clear", "partly"):
            for _ in range(STAR_COUNT):
                x = self._random.uniform(4, self.w - 4)
                y = self._random.uniform(4, self.h * 0.55)
                size = self._random.choice([1, 1, 1.5])
                self.create_oval(x, y, x + size, y + size,
                                 fill="#FFFFFF", outline="")

    def _draw_ground(self) -> None:
        p = self.style.p
        top = self.h * 0.82
        self.create_rectangle(0, top, self.w, self.h, fill=p.ground, outline=p.ground)

    def _draw_luminary(self) -> None:
        p = self.style.p
        cx, cy = self.w * 0.22, self.h * 0.30
        radius = self.h * 0.15
        if self.is_day:
            for index in range(8):
                import math
                angle = index * math.pi / 4.0 + 0.2
                self.create_line(cx + math.cos(angle) * radius * 1.5,
                                 cy + math.sin(angle) * radius * 1.5,
                                 cx + math.cos(angle) * radius * 2.1,
                                 cy + math.sin(angle) * radius * 2.1,
                                 fill=p.sun, width=2, capstyle="round")
            self.create_oval(cx - radius, cy - radius, cx + radius, cy + radius,
                             fill=p.sun, outline="")
        else:
            self._draw_moon(cx, cy, radius, backdrop=p.sky_top)

    def _draw_moon(self, cx: float, cy: float, radius: float,
                   backdrop: Optional[str] = None) -> None:
        """The Moon as it really looks tonight: dark disc, lit part on top.

        The two greys are derived from whatever is behind the moon rather
        than taken straight from the palette, because a phase you can't read
        at a glance is just a grey circle. This keeps the lit part near
        white and the unlit part clearly darker in both themes.
        """
        p = self.style.p
        behind = backdrop or p.sky_top
        unlit = mix(behind, "#FFFFFF", 0.24)
        glow = mix(behind, "#FFFFFF", 0.92)

        when = self.moon_at
        lit = moon.illumination(when)
        waxing = moon.is_waxing(when)

        # A thumbnail-sized moon can't show a 3% sliver - it lands inside a
        # single pixel and the badge just looks like a dark disc. Give any
        # moon that is genuinely lit at all a sliver you can actually see,
        # while a true new moon still draws nothing. This affects the
        # drawing only; core.moon keeps reporting the real figure.
        drawn = lit
        if 0.004 < lit < MIN_VISIBLE_SLIVER:
            drawn = MIN_VISIBLE_SLIVER

        self.create_oval(cx - radius, cy - radius, cx + radius, cy + radius,
                         fill=unlit, outline="")
        points = moon.outline(cx, cy, radius, drawn, waxing)
        if points:
            # A nearly full moon is a disc; the polygon would only alias it.
            if drawn > 0.985:
                self.create_oval(cx - radius, cy - radius,
                                 cx + radius, cy + radius,
                                 fill=glow, outline="")
            else:
                self.create_polygon(points, fill=glow, outline="",
                                    smooth=False)
        # Just enough edge to separate the disc from the sky. Any brighter
        # and the ring reads as a full moon whatever the phase is.
        self.create_oval(cx - radius, cy - radius, cx + radius, cy + radius,
                         fill="", outline=mix(unlit, glow, 0.18), width=1)

    def _draw_moon_badge(self) -> None:
        """A small phase indicator in the top right, whatever the weather.

        It sits on its own faint disc so it stays readable against a bright
        daytime sky as well as a dark one.
        """
        if self.w < 90 or self.h < 60:
            return
        p = self.style.p
        radius = MOON_BADGE_RADIUS
        cx = self.w - radius - 12
        cy = radius + 11
        halo = mix(p.sky_top, "#000000", 0.42)
        self.create_oval(cx - radius - 5, cy - radius - 5,
                         cx + radius + 5, cy + radius + 5,
                         fill=halo, outline="")
        self._draw_moon(cx, cy, radius, backdrop=halo)

    def _draw_cloud(self, cx: float, cy: float, size: float, colour: str) -> None:
        self.create_oval(cx - size * 1.25, cy - size * 0.35,
                         cx - size * 0.15, cy + size * 0.75,
                         fill=colour, outline="")
        self.create_oval(cx - size * 0.70, cy - size * 0.85,
                         cx + size * 0.55, cy + size * 0.55,
                         fill=colour, outline="")
        self.create_oval(cx + size * 0.10, cy - size * 0.35,
                         cx + size * 1.20, cy + size * 0.70,
                         fill=colour, outline="")
        round_rect(self, cx - size * 1.20, cy + size * 0.18,
                   cx + size * 1.15, cy + size * 0.74, size * 0.28,
                   fill=colour, outline=colour)

    def _draw_fog(self) -> None:
        p = self.style.p
        colour = mix(p.cloud, p.sky_bottom, 0.35)
        for index in range(3):
            y = self.h * (0.56 + index * 0.08)
            inset = self.w * (0.10 + index * 0.05)
            self.create_line(inset, y, self.w - inset, y,
                             fill=colour, width=3, capstyle="round")

    def _draw_snow_mound(self) -> None:
        p = self.style.p
        top = self.h * 0.82
        self.create_rectangle(0, top, self.w, self.h, fill=p.snow, outline=p.snow)
        self.create_oval(self.w * 0.05, top - self.h * 0.07,
                         self.w * 0.38, top + self.h * 0.12,
                         fill=p.snow, outline="")
        self.create_oval(self.w * 0.55, top - self.h * 0.05,
                         self.w * 0.95, top + self.h * 0.12,
                         fill=p.snow, outline="")

    def _draw_glaze(self) -> None:
        p = self.style.p
        top = self.h * 0.82
        self.create_rectangle(0, top, self.w, self.h, fill=p.ice, outline=p.ice)
        shine = mix(p.ice, "#FFFFFF", 0.55)
        for index in range(4):
            x = self.w * (0.10 + index * 0.24)
            self.create_line(x, top + self.h * 0.07, x + self.w * 0.10,
                             top + self.h * 0.07, fill=shine, width=2,
                             capstyle="round")

    def _draw_bolt(self) -> None:
        p = self.style.p
        cx, cy = self.w * 0.44, self.h * 0.52
        self.create_polygon(
            cx, cy, cx + 10, cy, cx + 2, cy + 14, cx + 12, cy + 14,
            cx - 6, cy + 34, cx - 1, cy + 17, cx - 9, cy + 17,
            fill=p.warning, outline="")

    def _draw_readout(self) -> None:
        """Temperature and caption, with a scrim so they stay readable."""
        p, f = self.style.p, self.style.f
        if not (self.temperature or self.caption or self.detail):
            return
        scrim = mix(p.sky_bottom, "#000000", 0.35 if not p.is_dark else 0.45)
        round_rect(self, 8, self.h - 44, min(self.w - 8, 230), self.h - 6, 10,
                   fill=scrim, outline=scrim)
        if self.temperature:
            self.create_text(18, self.h - 25, text=self.temperature, anchor="w",
                             fill="#FFFFFF", font=f.title(19))
        offset = 68 if self.temperature else 18
        if self.caption:
            self.create_text(offset, self.h - 32, text=self.caption, anchor="w",
                             fill="#FFFFFF", font=f.heading(11))
        if self.detail:
            self.create_text(offset, self.h - 17, text=self.detail, anchor="w",
                             fill=mix("#FFFFFF", p.sky_bottom, 0.35),
                             font=f.tiny(9))

    # -- particles -----------------------------------------------------------
    def _seed_particles(self, kind: str, count: int) -> None:
        p = self.style.p
        floor = self.h * 0.84
        for _ in range(count):
            x = self._random.uniform(2, self.w - 2)
            y = self._random.uniform(self.h * 0.12, floor)
            if kind == "snow":
                size = self._random.uniform(1.6, 3.2)
                item = self.create_oval(x, y, x + size, y + size,
                                        fill=p.snow, outline="")
                speed = self._random.uniform(0.5, 1.3)
                drift = self._random.uniform(-0.45, 0.45)
            elif kind == "ice":
                size = self._random.uniform(1.4, 2.4)
                if self._random.random() < 0.5:
                    item = self.create_oval(x, y, x + size, y + size,
                                            fill=p.ice, outline="")
                else:
                    item = self.create_line(x, y, x - 1.2, y + 5,
                                            fill=p.ice, width=1)
                speed = self._random.uniform(1.8, 3.0)
                drift = -0.35
            else:  # rain
                item = self.create_line(x, y, x - 1.6, y + 7,
                                        fill=p.rain, width=1)
                speed = self._random.uniform(2.4, 4.0)
                drift = -0.5
            self._particles.append(
                {"id": item, "speed": speed, "drift": drift, "floor": floor})

    def _tick(self) -> None:
        if not self._running or not self.winfo_exists():
            self._running = False
            return
        if self.animating and self._particles:
            floor = self.h * 0.84
            for particle in self._particles:
                try:
                    coords = self.coords(particle["id"])
                except Exception:
                    continue
                if not coords:
                    continue
                dy, dx = particle["speed"], particle["drift"]
                if coords[1] >= floor:
                    # recycle to the top rather than creating new items
                    shift_y = -(coords[1] - self.h * 0.10)
                    shift_x = self._random.uniform(0, self.w) - coords[0]
                    moved = [coords[i] + (shift_x if i % 2 == 0 else shift_y)
                             for i in range(len(coords))]
                else:
                    moved = [coords[i] + (dx if i % 2 == 0 else dy)
                             for i in range(len(coords))]
                try:
                    self.coords(particle["id"], *moved)
                except Exception:
                    continue
        self.after(FRAME_MS, self._tick)
