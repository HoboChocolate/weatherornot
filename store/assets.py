"""
Store graphics for Weather Or Not.

Drawn, not exported from a design tool, for the same reason everything
else in this project is: the palette is the app's own (desktop/ui/theme.py)
and the mark is the same clock-and-snowflake as the adaptive icon, so the
listing and the app cannot drift apart.

Play wants the 512x512 icon square and unrounded - it applies its own
mask - and the feature graphic at exactly 1024x500 with no transparency.
"""
import math
import cairocffi as cairo

BG        = (0x0E / 255, 0x14 / 255, 0x19 / 255)
SKY_TOP   = (0x10 / 255, 0x1F / 255, 0x2E / 255)
SKY_LOW   = (0x1D / 255, 0x33 / 255, 0x47 / 255)
ACCENT    = (0x4F / 255, 0xB3 / 255, 0xF0 / 255)
SNOW      = (0xEA / 255, 0xF4 / 255, 0xFB / 255)
TEXT      = (0xF2 / 255, 0xF6 / 255, 0xF8 / 255)
DIM       = (0x9A / 255, 0xA8 / 255, 0xB2 / 255)
GROUND    = (0x22 / 255, 0x32 / 255, 0x40 / 255)


def mark(ctx, cx, cy, r, ring=ACCENT, flake=SNOW):
    """The clock face with a snowflake where the hands would be."""
    stroke = r * 0.165

    ctx.set_source_rgb(*ring)
    ctx.set_line_width(stroke)
    ctx.set_line_cap(cairo.LINE_CAP_ROUND)
    ctx.arc(cx, cy, r, 0, 2 * math.pi)
    ctx.stroke()

    # the two bells, at ten past ten o'clock angles
    for side in (-1, 1):
        a = math.radians(225 if side < 0 else 315)
        x0 = cx + math.cos(a) * r * 0.88
        y0 = cy + math.sin(a) * r * 0.88
        x1 = cx + math.cos(a) * r * 1.42
        y1 = cy + math.sin(a) * r * 1.42
        ctx.move_to(x0, y0)
        ctx.line_to(x1, y1)
        ctx.stroke()

    # A six-armed snowflake.
    #
    # The barbs branch partway along each arm and angle *outward*, like a
    # fir branch. Putting them at the tip angled inward - which is what
    # the first attempt did - draws six arrowheads, and that is exactly
    # what it looked like.
    ctx.set_source_rgb(*flake)
    ctx.set_line_width(stroke * 0.58)
    arm = r * 0.64
    for spoke in range(6):
        a = math.radians(90 + spoke * 60)
        dx, dy = math.cos(a), math.sin(a)
        ctx.move_to(cx, cy)
        ctx.line_to(cx + dx * arm, cy + dy * arm)
        ctx.stroke()
        for along, length in ((0.42, 0.26), (0.72, 0.19)):
            bx = cx + dx * arm * along
            by = cy + dy * arm * along
            for turn in (-48, 48):
                b = a + math.radians(turn)
                ctx.move_to(bx, by)
                ctx.line_to(bx + math.cos(b) * arm * length,
                            by + math.sin(b) * arm * length)
                ctx.stroke()


def flakes(ctx, x0, y0, x1, y1, count, seed=7, size=1.0, keep_clear=None):
    """Scattered snow, from a fixed sequence so the art never shifts.

    keep_clear is a rectangle the snow stays out of. Without it, flakes
    land between the letters of the title and read as dirt on the image
    rather than as weather.
    """
    value = seed
    ctx.set_source_rgba(*SNOW, 0.75)
    placed = 0
    attempts = 0
    while placed < count and attempts < count * 12:
        attempts += 1
        value = (value * 1103515245 + 12345) % 2147483648
        fx = x0 + (value / 2147483648) * (x1 - x0)
        value = (value * 1103515245 + 12345) % 2147483648
        fy = y0 + (value / 2147483648) * (y1 - y0)
        value = (value * 1103515245 + 12345) % 2147483648
        r = (1.4 + (value / 2147483648) * 2.6) * size
        if keep_clear is not None:
            kx0, ky0, kx1, ky1 = keep_clear
            if kx0 - r < fx < kx1 + r and ky0 - r < fy < ky1 + r:
                continue
        ctx.arc(fx, fy, r, 0, 2 * math.pi)
        ctx.fill()
        placed += 1


def drift(ctx, width, baseline, height, colour=GROUND):
    ctx.set_source_rgb(*colour)
    ctx.move_to(0, baseline + height)
    ctx.line_to(0, baseline)
    steps = 7
    for s in range(steps):
        x0 = width * s / steps
        x1 = width * (s + 1) / steps
        lift = height * (0.55 if s % 2 else 0.2)
        ctx.curve_to(x0 + (x1 - x0) * 0.4, baseline - lift,
                     x0 + (x1 - x0) * 0.6, baseline + lift * 0.4,
                     x1, baseline)
    ctx.line_to(width, baseline + height)
    ctx.close_path()
    ctx.fill()


# ------------------------------------------------------------------ icon

def store_icon(path="store/play-icon-512.png"):
    size = 512
    surface = cairo.ImageSurface(cairo.FORMAT_RGB24, size, size)
    ctx = cairo.Context(surface)

    sky = cairo.LinearGradient(0, 0, 0, size)
    sky.add_color_stop_rgb(0, *SKY_TOP)
    sky.add_color_stop_rgb(1, *BG)
    ctx.set_source(sky)
    ctx.paint()

    flakes(ctx, 24, 24, size - 24, size - 90, 26, seed=11, size=1.5)
    drift(ctx, size, size * 0.84, size * 0.2)
    mark(ctx, size / 2, size * 0.45, size * 0.235)

    surface.write_to_png(path)
    return path


# --------------------------------------------------------- feature graphic

def feature_graphic(path="store/play-feature-1024x500.png"):
    w, h = 1024, 500
    surface = cairo.ImageSurface(cairo.FORMAT_RGB24, w, h)
    ctx = cairo.Context(surface)

    sky = cairo.LinearGradient(0, 0, 0, h)
    sky.add_color_stop_rgb(0, *SKY_TOP)
    sky.add_color_stop_rgb(1, *SKY_LOW)
    ctx.set_source(sky)
    ctx.paint()

    # The title block, left clear so the snow does not read as dirt.
    flakes(ctx, 0, 0, w, h - 60, 70, seed=23, size=1.1,
           keep_clear=(352, 160, 972, 348))
    drift(ctx, w, h * 0.88, h * 0.16)

    mark(ctx, 182, h * 0.44, 108)

    ctx.select_font_face("Archivo", cairo.FONT_SLANT_NORMAL,
                         cairo.FONT_WEIGHT_BOLD)
    ctx.set_source_rgb(*TEXT)
    ctx.set_font_size(76)
    ctx.move_to(360, 228)
    ctx.show_text("Weather Or Not")

    ctx.select_font_face("Archivo", cairo.FONT_SLANT_NORMAL,
                         cairo.FONT_WEIGHT_NORMAL)
    ctx.set_source_rgb(*DIM)
    ctx.set_font_size(31)
    ctx.move_to(362, 284)
    ctx.show_text("Wakes you earlier only when it snowed")

    ctx.set_source_rgb(*ACCENT)
    ctx.set_font_size(27)
    ctx.move_to(362, 332)
    ctx.show_text("Sleep in on every other morning")

    surface.write_to_png(path)
    return path


if __name__ == "__main__":
    print(store_icon())
    print(feature_graphic())
