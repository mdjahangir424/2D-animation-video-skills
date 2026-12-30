"""Natural scenery pieces: skies, clouds, grass, soil, plants, huts and water.

Static art is painted once (supersampled, seeded) and cached; only the parts that
should move (wind, ripples, twinkling) are redrawn per frame.
"""
from __future__ import annotations

import math
import random
from functools import lru_cache
from PIL import Image, ImageChops, ImageDraw, ImageFilter

SS = 3


def mix(a, b, p):
    return tuple(round(a[i] + (b[i] - a[i]) * p) for i in range(3))


def rgb(color):
    return Image.new("RGB", (1, 1), color).getpixel((0, 0))


def curve(points, steps=8):
    """A smooth closed outline through `points` (Catmull-Rom)."""
    out, n = [], len(points)
    for i in range(n):
        p0, p1, p2, p3 = (points[(i + j - 1) % n] for j in range(4))
        for step in range(steps):
            u = step / steps
            out.append(tuple(0.5 * (2 * p1[c] + (p2[c] - p0[c]) * u
                                    + (2 * p0[c] - 5 * p1[c] + 4 * p2[c] - p3[c]) * u ** 2
                                    + (3 * p1[c] - p0[c] - 3 * p2[c] + p3[c]) * u ** 3) for c in (0, 1)))
    return out


def vertical(size, stops):
    """Vertical gradient through [(position 0..1, color), ...]."""
    ramp = Image.new("RGB", (1, 256))
    stops = [(p, rgb(c)) for p, c in stops]
    for i in range(256):
        y = i / 255
        lo, hi = stops[0], stops[-1]
        for a, b in zip(stops, stops[1:]):
            if a[0] <= y <= b[0]:
                lo, hi = a, b
                break
        span = hi[0] - lo[0]
        ramp.putpixel((0, i), mix(lo[1], hi[1], (y - lo[0]) / span if span else 0))
    return ramp.resize((max(1, size[0]), max(1, size[1])), Image.Resampling.BILINEAR)


def paste(canvas, sprite, x, y):
    """Paste an RGBA sprite with its top-left corner at (x, y)."""
    canvas.paste(sprite, (round(x), round(y)), sprite)


def paste_base(canvas, sprite, x, y):
    """Paste a sprite so that its bottom centre stands on (x, y)."""
    paste(canvas, sprite, x - sprite.width / 2, y - sprite.height)


def _done(image):
    return image.resize((max(1, image.width // SS), max(1, image.height // SS)), Image.Resampling.LANCZOS)


# ---------------------------------------------------------------- sky ---------

@lru_cache(maxsize=32)
def cloud(width, seed):
    """A soft cumulus: lit puffs on top, a flat shaded belly, feathered edges."""
    width = max(12, width)
    height = max(8, int(width * 0.52))
    rng = random.Random(f"cloud{seed}")
    alpha = Image.new("L", (width, height), 0)
    d = ImageDraw.Draw(alpha)
    base = height * 0.74
    for i in range(26):
        p = rng.random()
        r = height * (0.10 + 0.24 * math.sin(math.pi * p) * rng.uniform(0.7, 1.15))
        cx = width * (0.10 + 0.80 * p)
        cy = base - r * rng.uniform(0.45, 1.05)
        d.ellipse((cx - r, cy - r, cx + r, cy + r), fill=235)
    d.ellipse((width * 0.06, base - height * 0.16, width * 0.94, base + height * 0.05), fill=215)
    alpha = alpha.filter(ImageFilter.GaussianBlur(width * 0.014))
    body = vertical((width, height), [(0, "#FFFFFF"), (0.45, "#FDFCFB"), (0.8, "#DCE5F0"), (1, "#C9D6E6")])
    body = body.convert("RGBA")
    body.putalpha(alpha)
    return body


@lru_cache(maxsize=8)
def _sun_glow(radius):
    size = radius * 8
    glow = Image.new("L", (size, size), 0)
    d = ImageDraw.Draw(glow)
    for k in range(40, 0, -1):
        r = radius + (size / 2 - radius) * k / 40
        d.ellipse((size / 2 - r, size / 2 - r, size / 2 + r, size / 2 + r), fill=int(130 * (1 - k / 41) ** 2.2))
    sprite = Image.new("RGBA", (size, size), (255, 233, 170, 0))
    sprite.putalpha(glow)
    return sprite


def sun(canvas, x, y, radius):
    glow = _sun_glow(max(2, int(radius)))
    paste(canvas, glow, x - glow.width / 2, y - glow.height / 2)
    d = ImageDraw.Draw(canvas, "RGBA")
    for scale, color in ((1.16, (255, 226, 140, 110)), (1.0, (255, 220, 112, 255)), (0.82, (255, 236, 160, 255))):
        r = radius * scale
        d.ellipse((x - r, y - r, x + r, y + r), fill=color)


@lru_cache(maxsize=8)
def _milky_way(w, h):
    rng = random.Random("milkyway")
    haze = Image.new("L", (max(2, w // 4), max(2, h // 4)), 0)
    d = ImageDraw.Draw(haze)
    sw, sh = haze.size
    for _ in range(260):
        p = rng.random()
        cx = sw * p + rng.gauss(0, sw * 0.02)
        cy = sh * (0.50 - 0.46 * p) + rng.gauss(0, sh * 0.035)
        r = rng.uniform(0.006, 0.022) * sw
        d.ellipse((cx - r, cy - r, cx + r, cy + r), fill=rng.randint(14, 34))
    haze = haze.filter(ImageFilter.GaussianBlur(sw * 0.012)).resize((w, h), Image.Resampling.BICUBIC)
    band = Image.new("RGBA", (w, h), (178, 190, 238, 0))
    band.putalpha(haze)
    d = ImageDraw.Draw(band)
    for _ in range(420):  # faint star dust inside the band
        p = rng.random()
        x = w * p + rng.gauss(0, w * 0.03)
        y = h * (0.50 - 0.46 * p) + rng.gauss(0, h * 0.04)
        d.point((x, y), fill=(230, 236, 255, rng.randint(60, 190)))
    return band


@lru_cache(maxsize=8)
def _moon(radius):
    r = radius * SS
    size = r * 7
    glow = Image.new("L", (size, size), 0)
    d = ImageDraw.Draw(glow)
    c = size / 2
    for k in range(36, 0, -1):
        rr = r + (c - r) * k / 36
        d.ellipse((c - rr, c - rr, c + rr, c + rr), fill=int(105 * (1 - k / 37) ** 2.4))
    moon = Image.new("RGBA", (size, size), (196, 212, 255, 0))
    moon.putalpha(glow)
    disc = vertical((r * 2, r * 2), [(0, "#FFFDF0"), (1, "#E4E1CD")])  # RGB, so craters blend in
    shade = ImageDraw.Draw(disc, "RGBA")
    for dx, dy, rr, a in ((0.62, 0.70, 0.20, 70), (1.22, 1.20, 0.27, 55), (0.90, 1.38, 0.12, 60),
                          (1.34, 0.62, 0.14, 45), (0.50, 1.16, 0.10, 55), (1.04, 0.42, 0.08, 45)):
        shade.ellipse(((dx - rr) * r, (dy - rr) * r, (dx + rr) * r, (dy + rr) * r), fill=(150, 150, 140, a // 2 + 12))
    mask = Image.new("L", disc.size, 0)
    ImageDraw.Draw(mask).ellipse((0, 0, r * 2 - 1, r * 2 - 1), fill=255)
    moon.paste(disc, (int(c - r), int(c - r)), mask)
    return _done(moon)


def night_sky(frame, sky, t, strength=1.0):
    """Stars, milky way and moon, painted only where `frame` still shows the `sky` snapshot."""
    w, h = frame.size
    u = min(w, h)
    diff = ImageChops.difference(frame.convert("RGB"), sky)
    r, g, b = diff.split()
    open_sky = ImageChops.lighter(ImageChops.lighter(r, g), b).point(lambda v: 255 if v == 0 else 0)
    layer = Image.new("RGBA", frame.size, (0, 0, 0, 0))
    height = max(2, int(h * 0.62))
    layer.alpha_composite(_milky_way(w, height))
    d = ImageDraw.Draw(layer)
    rng = random.Random("stars")
    for i in range(190):
        x, y = rng.random() * w, rng.random() ** 1.25 * height
        big = i % 19 == 0
        size = u * (rng.uniform(0.0026, 0.0042) if big else rng.uniform(0.0007, 0.002))
        twinkle = 0.72 + 0.28 * math.sin(t * rng.uniform(1.2, 3.4) + rng.random() * 6.3)
        tone = rng.choice(((255, 255, 255), (206, 222, 255), (255, 236, 200)))
        d.ellipse((x - size, y - size, x + size, y + size), fill=(*tone, int(235 * twinkle)))
        if big:
            arm = size * 3.6
            d.line((x - arm, y, x + arm, y), fill=(*tone, int(90 * twinkle)))
            d.line((x, y - arm, x, y + arm), fill=(*tone, int(90 * twinkle)))
    moon = _moon(max(3, int(u * 0.062)))
    layer.alpha_composite(moon, (int(w * 0.82 - moon.width / 2), int(h * 0.13 - moon.height / 2)))
    if strength < 1:
        layer.putalpha(layer.getchannel("A").point(lambda v: int(v * strength)))
    layer.putalpha(ImageChops.multiply(layer.getchannel("A"), open_sky))
    frame.alpha_composite(layer)


def fireflies(frame, t, strength=1.0):
    w, h = frame.size
    u = min(w, h)
    layer = Image.new("RGBA", frame.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    rng = random.Random("fireflies")
    for _ in range(22):
        x, y, phase = rng.random() * w, rng.uniform(h * 0.56, h * 0.93), rng.random() * math.tau
        x += math.sin(t * 0.7 + phase) * u * 0.03
        y += math.cos(t * 0.9 + phase * 1.7) * u * 0.02
        glow = max(0.0, math.sin(t * 2.1 + phase * 3)) * strength
        for radius, alpha in ((0.011, 45), (0.006, 110), (0.0027, 255)):
            r = u * radius
            d.ellipse((x - r, y - r, x + r, y + r), fill=(222, 255, 140, int(alpha * glow)))
    frame.alpha_composite(layer)


# ---------------------------------------------------------------- land --------

@lru_cache(maxsize=64)
def ridge(w, h, base, amp, seed, top, bottom, trees=0.0):
    """A rolling far bank or hill, optionally crowned with a distant tree line."""
    rng = random.Random(f"ridge{seed}")
    wide = w * 3
    layer = Image.new("L", (wide * 2, h * 2), 0)
    d = ImageDraw.Draw(layer)
    phase = rng.random() * 6.3
    cycles = 4.0

    def height(x):
        a = x / wide * math.tau * cycles
        return base + math.sin(a + phase) * amp + math.sin(a * 2.0 + phase * 2) * amp * 0.35

    pts = [(x * 2, height(x) * 2) for x in range(0, wide + 4, 4)]
    d.polygon(pts + [(wide * 2, h * 2), (0, h * 2)], fill=255)
    if trees:
        x = 0.0
        while x < wide:
            r = trees * rng.uniform(0.35, 1.0)
            y = height(x) - r * rng.uniform(0.2, 0.8)
            for dx, dy, k in ((0, 0, 1.0), (-0.7, 0.35, 0.72), (0.7, 0.3, 0.68)):
                cx, cy, rr = (x + dx * r) * 2, (y + dy * r) * 2, r * k * 2
                d.ellipse((cx - rr, cy - rr, cx + rr, cy + rr), fill=255)
            x += r * rng.uniform(0.7, 2.1)
    mask = layer.resize((wide, h), Image.Resampling.LANCZOS)
    first = max(0, int(base - amp * 1.4 - trees * 2))
    paint = Image.new("RGB", (wide, h), rgb(top))
    paint.paste(vertical((wide, max(1, int(base + amp) - first + int(h * 0.12))), [(0, top), (1, bottom)]),
                (0, first))
    out = paint.convert("RGBA")
    out.putalpha(mask)
    return out


def draw_ridge(canvas, scroll_x, base, amp, seed, top, bottom, trees=0.0):
    w, h = canvas.size
    strip = ridge(w, h, int(base), int(amp), seed, top, bottom, int(trees))
    offset = -(w + scroll_x) % (w * 3 / 4) - w * 3 / 4  # the profile repeats every quarter strip
    paste(canvas, strip, offset, 0)


@lru_cache(maxsize=16)
def ground(w, h, horizon, far, near, blade_dark, blade_light, seed, blades=1.0):
    """A textured ground plane: colour patches and blades that grow with nearness."""
    depth = max(1, h - horizon)
    u = min(w, h)
    rng = random.Random(f"ground{seed}")
    image = vertical((w, depth), [(0, far), (1, near)])
    patches = Image.new("RGBA", image.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(patches)
    for _ in range(90):
        x, p = rng.random() * w, rng.random()
        rx = u * (0.03 + 0.11 * p) * rng.uniform(0.6, 1.4)
        y = p * depth
        tone = rgb(rng.choice((blade_dark, blade_light)))
        for k in (-w, 0, w):  # wrap so the tile can scroll seamlessly
            d.ellipse((x + k - rx, y - rx * 0.16, x + k + rx, y + rx * 0.16), fill=(*tone, 46))
    image = image.convert("RGBA")
    image.alpha_composite(patches.filter(ImageFilter.GaussianBlur(u * 0.008)))
    d = ImageDraw.Draw(image)
    count = int(w * depth / max(1, (u * 0.0105) ** 2) * 0.16 * blades)
    for _ in range(count):
        p = rng.random() ** 0.85
        x, y = rng.random() * w, p * depth
        length = u * (0.004 + 0.017 * p) * rng.uniform(0.6, 1.4)
        lean = rng.uniform(-0.5, 0.5) * length
        tone = mix(rgb(blade_dark), rgb(blade_light), rng.random())
        for k in (-w, 0, w) if x < length or x > w - length else (0,):
            d.line((x + k, y, x + k + lean, y - length), fill=(*tone, 255), width=max(1, int(u * (0.0014 + 0.0016 * p))))
    return image


def draw_ground(canvas, horizon, scroll_x, far, near, blade_dark, blade_light, seed, blades=1.0):
    w, h = canvas.size
    tile = ground(w, h, int(horizon), far, near, blade_dark, blade_light, seed, blades)
    offset = -scroll_x % w
    for x in (offset - w, offset):
        paste(canvas, tile, x, int(horizon))


def tufts(d, w, u, y0, y1, count, t, scroll=0.0, seed="tufts", flowers=()):
    """Foreground grass clumps with curved blades that sway in a gentle wind."""
    rng = random.Random(seed)
    greens = ("#3F7A36", "#57923F", "#72AA48", "#336B35", "#8CBB52")
    for _ in range(count):
        x = (rng.uniform(0, w) - scroll) % (w + u * 0.06) - u * 0.03
        y = rng.uniform(y0, y1)
        near = (y - y0) / max(1.0, y1 - y0)
        height = u * (0.016 + 0.028 * near) * rng.uniform(0.7, 1.25)
        wind = math.sin(t * 1.7 + x / u * 4) * height * 0.11
        for _blade in range(5):
            root = x + rng.uniform(-0.35, 0.35) * height
            tip = root + rng.uniform(-0.8, 0.8) * height + wind
            top = y - height * rng.uniform(0.55, 1.0)
            half = max(0.8, height * 0.055)
            mid = ((root + tip) / 2 - (tip - root) * 0.12, (y + top) / 2 - height * 0.08)
            d.polygon([(root - half, y), (mid[0] - half * 0.6, mid[1]), (tip, top),
                       (mid[0] + half * 0.6, mid[1]), (root + half, y)], fill=rng.choice(greens))
        if flowers and rng.random() < 0.16:
            fx, fy, r = x + wind, y - height * 0.9, height * 0.13
            petal = rng.choice(flowers)
            for k in range(5):
                a = k * math.tau / 5
                cx, cy = fx + math.cos(a) * r, fy + math.sin(a) * r * 0.8
                d.ellipse((cx - r * 0.75, cy - r * 0.6, cx + r * 0.75, cy + r * 0.6), fill=petal)
            d.ellipse((fx - r * 0.55, fy - r * 0.45, fx + r * 0.55, fy + r * 0.45), fill="#FFD447")


@lru_cache(maxsize=16)
def path(w, h, horizon, u, bend, seed, soil="#C9A16F", edge="#A98150"):
    """A winding dirt road with soft grassy edges, wheel ruts and pebbles."""
    rng = random.Random(f"path{seed}")
    big_w, big_h = w * 2, h * 2
    image = Image.new("RGBA", (big_w, big_h), (0, 0, 0, 0))
    d = ImageDraw.Draw(image)
    steps = 46

    def centre(p):
        return (w * 0.5 + math.sin(p * math.pi * 1.7 + 0.35) * w * bend * (1 - p * 0.55)) * 2

    def half(p):
        return (u * 0.011 + u * 0.19 * p ** 1.6) * 2

    def y_at(p):
        return (horizon + (h - horizon) * p) * 2

    def band(scale, shift=0.0, jitter=0.0):
        left, right = [], []
        for i in range(steps + 1):
            p = i / steps
            x, wide = centre(p) + shift * half(p), half(p) * scale
            left.append((x - wide + rng.uniform(-jitter, jitter) * wide, y_at(p)))
            right.append((x + wide + rng.uniform(-jitter, jitter) * wide, y_at(p)))
        return left + right[::-1]

    d.polygon(band(1.14, jitter=0.07), fill=edge)
    d.polygon(band(1.0, jitter=0.04), fill=soil)
    light = mix(rgb(soil), (255, 240, 205), 0.35)
    d.polygon(band(0.34), fill=(*mix(rgb(soil), light, 0.55), 255))
    for shift in (-0.52, 0.52):  # wheel ruts
        d.polygon(band(0.09, shift, jitter=0.25), fill=(*mix(rgb(soil), rgb(edge), 0.75), 255))
    for _ in range(420):
        p = rng.random()
        x = centre(p) + rng.uniform(-1.05, 1.05) * half(p)
        r = (u * 0.0012 + u * 0.0046 * p) * 2 * rng.uniform(0.5, 1.3)
        tone = rng.choice((edge, "#8E6B43", "#E4C89B", "#B7925F"))
        d.ellipse((x - r, y_at(p) - r * 0.55, x + r, y_at(p) + r * 0.55), fill=tone)
    for _ in range(260):  # grass creeping over the verge
        p = rng.random()
        x = centre(p) + rng.choice((-1, 1)) * half(p) * rng.uniform(1.0, 1.2)
        length = (u * 0.004 + u * 0.016 * p) * 2
        for lean in (-0.5, 0.1, 0.6):
            d.line((x, y_at(p), x + lean * length, y_at(p) - length * rng.uniform(0.5, 1.0)),
                   fill=rng.choice(("#4F8A3B", "#6DA447", "#3F7535")), width=max(2, int(u * 0.004)))
    return image.resize((w, h), Image.Resampling.LANCZOS)


# ---------------------------------------------------------------- plants ------

def _canvas(w, h):
    image = Image.new("RGBA", (w * SS, h * SS), (0, 0, 0, 0))
    return image, ImageDraw.Draw(image)


def foliage(d, rng, cx, cy, rx, ry, s, tones, count):
    """A clump made of many small pointed leaves, darker below and lit above."""
    dark, mid, light = tones
    d.ellipse((cx - rx * 0.8, cy - ry * 0.75, cx + rx * 0.8, cy + ry * 0.85), fill=dark)
    for i in range(count):
        a, q = rng.random() * math.tau, math.sqrt(rng.random())
        x, y = cx + math.cos(a) * rx * q, cy + math.sin(a) * ry * q
        lift = (y - cy) / ry + (x - cx) / rx * 0.35 + rng.uniform(-0.55, 0.55)
        tone = light if lift < -0.35 else (mid if lift < 0.45 else dark)
        angle = rng.uniform(-0.9, 0.9) + (math.pi if x < cx else 0)
        length = s * rng.uniform(0.030, 0.050)
        ux, uy = math.cos(angle) * length, math.sin(angle) * length
        d.polygon([(x - ux, y - uy), (x - uy * 0.45, y + ux * 0.45), (x + ux, y + uy),
                   (x + uy * 0.45, y - ux * 0.45)], fill=tone)


@lru_cache(maxsize=48)
def tree(size, seed=0, tone=(63, 140, 80)):
    """A broad shade tree with roots, forked branches and layered leaf clumps."""
    size = max(16, size)
    image, d = _canvas(int(size * 1.25), int(size * 1.12))
    s = size * SS
    ox, oy = image.width / 2, image.height - s * 0.015
    rng = random.Random(f"tree{seed}")
    bark, bark_dark, bark_light = "#7B5634", "#59391F", "#9C754C"

    def at(x, y):
        return ox + x * s, oy + y * s

    d.ellipse((ox - s * 0.30, oy - s * 0.03, ox + s * 0.30, oy + s * 0.015), fill=(30, 45, 25, 70))
    d.polygon([at(-0.14, 0.0), at(-0.07, -0.06), at(-0.052, -0.34), at(-0.04, -0.52), at(0.045, -0.52),
               at(0.055, -0.3), at(0.075, -0.06), at(0.15, 0.0), at(0.03, -0.018), at(-0.02, 0.0)], fill=bark)
    for limb, width in (((( -0.02, -0.40), (-0.17, -0.56), (-0.30, -0.62)), 0.036),
                        (((0.02, -0.44), (0.16, -0.58), (0.31, -0.66)), 0.034),
                        (((0.0, -0.48), (-0.02, -0.66), (-0.09, -0.80)), 0.03),
                        (((0.01, -0.50), (0.09, -0.70), (0.12, -0.84)), 0.026)):
        d.line([at(*p) for p in limb], fill=bark, width=max(1, int(width * s)), joint="curve")
    for _ in range(34):
        x, y = rng.uniform(-0.038, 0.04), rng.uniform(-0.48, -0.03)
        d.line([at(x, y), at(x + rng.uniform(-0.008, 0.008), y + rng.uniform(0.02, 0.07))],
               fill=rng.choice((bark_dark, bark_dark, bark_light)), width=max(1, int(s * 0.006)))
    tones = (mix(tone, (10, 35, 25), 0.42), tone, mix(tone, (214, 232, 120), 0.45))
    for cx, cy, rx, ry in ((-0.30, -0.63, 0.22, 0.15), (0.31, -0.66, 0.22, 0.16), (-0.13, -0.60, 0.20, 0.13),
                           (0.14, -0.60, 0.20, 0.13), (-0.17, -0.80, 0.24, 0.17), (0.17, -0.82, 0.24, 0.17),
                           (0.0, -0.91, 0.22, 0.16), (0.0, -0.73, 0.25, 0.17)):
        foliage(d, rng, *at(cx, cy), rx * s, ry * s, s, tones, 120)
    return _done(image)


@lru_cache(maxsize=16)
def palm(size, seed=0):
    """A coconut palm: ringed, leaning trunk and drooping feathered fronds."""
    size = max(16, size)
    image, d = _canvas(int(size * 0.95), int(size * 1.1))
    s = size * SS
    ox, oy = image.width / 2, image.height - s * 0.01
    rng = random.Random(f"palm{seed}")
    lean = rng.choice((-1, 1)) * rng.uniform(0.06, 0.12)

    def trunk(p):
        return ox + lean * s * p ** 1.8, oy - s * 0.80 * p

    for i in range(30):
        p, q = i / 30, (i + 1) / 30
        half = s * (0.034 - 0.016 * p)
        (x0, y0), (x1, y1) = trunk(p), trunk(q)
        d.polygon([(x0 - half, y0), (x0 + half, y0), (x1 + half * 0.92, y1), (x1 - half * 0.92, y1)],
                  fill="#94704A" if i % 2 else "#84603F")
        d.line((x0 - half, y0, x0 + half, y0), fill="#62442A", width=max(1, int(s * 0.005)))
    tx, ty = trunk(1.0)
    for angle, reach, drop, tone in ((-168, 0.40, 0.20, "#2F6B39"), (-12, 0.40, 0.22, "#2F6B39"),
                                     (-92, 0.20, 0.02, "#397B40"), (-135, 0.38, 0.13, "#3F8842"),
                                     (-45, 0.38, 0.14, "#3F8842"), (172, 0.34, 0.26, "#4C9748"),
                                     (8, 0.34, 0.27, "#4C9748"), (-112, 0.30, 0.10, "#57A34C")):
        a = math.radians(angle)
        spine = []
        for i in range(15):
            p = i / 14
            spine.append((tx + math.cos(a) * reach * s * p, ty + math.sin(a) * reach * s * p + drop * s * p * p))
        for i in range(1, 14):
            (x0, y0), (x1, y1) = spine[i - 1], spine[i]
            heading = math.atan2(y1 - y0, x1 - x0)
            length = s * 0.12 * math.sin(math.pi * (i + 1) / 16)
            for side in (-1, 1):
                b = heading + side * 1.0
                end = (x1 + math.cos(b) * length, y1 + math.sin(b) * length + length * 0.35)
                d.polygon([(x0, y0), end, (x1, y1)], fill=tone)
        d.line(spine, fill="#8DB45A", width=max(1, int(s * 0.007)), joint="curve")
    for dx, dy in ((-0.035, 0.025), (0.03, 0.03), (0.0, 0.055)):
        cx, cy, r = tx + dx * s, ty + dy * s, s * 0.028
        d.ellipse((cx - r, cy - r, cx + r, cy + r), fill="#6F8E34", outline="#46601F", width=max(1, int(s * 0.005)))
    return _done(image)


@lru_cache(maxsize=16)
def banana(size, seed=0):
    """A clump of banana plants with broad, torn, ribbed leaves."""
    size = max(16, size)
    image, d = _canvas(int(size * 1.3), int(size * 1.1))
    s = size * SS
    ox, oy = image.width / 2, image.height - s * 0.01
    rng = random.Random(f"banana{seed}")
    for dx, top in ((-0.10, 0.48), (0.09, 0.40), (0.0, 0.56)):
        d.polygon([(ox + (dx - 0.032) * s, oy), (ox + (dx + 0.032) * s, oy),
                   (ox + (dx + 0.017) * s, oy - top * s), (ox + (dx - 0.017) * s, oy - top * s)], fill="#86A84F")
        d.line((ox + dx * s, oy, ox + (dx + 0.006) * s, oy - top * s), fill="#A8C46C", width=max(1, int(s * 0.009)))
        for k, angle in enumerate((-158, -118, -90, -58, -22)):
            a = math.radians(angle + rng.uniform(-9, 9))
            reach = s * rng.uniform(0.34, 0.46)
            drop = s * (0.20 if abs(angle + 90) > 40 else 0.06)
            spine = [(ox + dx * s + math.cos(a) * reach * i / 12,
                      oy - top * s + math.sin(a) * reach * i / 12 + drop * (i / 12) ** 2) for i in range(13)]
            upper, lower = [], []
            for i, (x, y) in enumerate(spine):
                wide = s * 0.078 * math.sin(math.pi * (0.06 + 0.9 * i / 12)) * (0.72 if i in (5, 9) else 1.0)
                nx, ny = -math.sin(a), math.cos(a)
                upper.append((x + nx * wide, y + ny * wide))
                lower.append((x - nx * wide, y - ny * wide))
            tone = ("#3D8239", "#58A043", "#6BAF4A", "#4C9140", "#397B37")[k]
            d.polygon(upper + lower[::-1], fill=tone)
            for i in range(2, 12, 2):
                for side in (upper, lower):
                    d.line((spine[i - 1], side[i]), fill="#2F6A30", width=max(1, int(s * 0.004)))
            d.line(spine, fill="#B5D27A", width=max(1, int(s * 0.010)), joint="curve")
    return _done(image)


@lru_cache(maxsize=16)
def bamboo(size, seed=0):
    """A bamboo grove: jointed canes bending outward with narrow leaf sprays."""
    size = max(16, size)
    image, d = _canvas(int(size * 0.85), int(size * 1.08))
    s = size * SS
    ox, oy = image.width / 2, image.height - s * 0.01
    rng = random.Random(f"bamboo{seed}")

    def leaf(x, y, angle, length, tone):
        ux, uy = math.cos(angle) * length, math.sin(angle) * length
        d.polygon([(x, y), (x + ux * 0.45 - uy * 0.13, y + uy * 0.45 + ux * 0.13), (x + ux, y + uy),
                   (x + ux * 0.45 + uy * 0.13, y + uy * 0.45 - ux * 0.13)], fill=tone)

    for i in range(9):
        root = ox + rng.uniform(-0.13, 0.13) * s
        bend = (i - 4) / 4 * 0.20 + rng.uniform(-0.04, 0.04)
        height = rng.uniform(0.70, 0.98)
        cane = [(root + bend * s * (k / 10) ** 2, oy - height * s * k / 10) for k in range(11)]
        tone = rng.choice(("#8FA845", "#7E9A3C", "#A3B754"))
        d.line(cane, fill=tone, width=max(1, int(s * 0.018)), joint="curve")
        for x, y in cane[1:-1]:
            d.line((x - s * 0.012, y, x + s * 0.012, y), fill="#566B28", width=max(1, int(s * 0.006)))
        for k in range(4, 11):
            x, y = cane[k]
            for _ in range(9):
                angle = rng.uniform(-0.2, 1.25)
                angle = angle if rng.random() < 0.5 else math.pi - angle
                leaf(x + rng.uniform(-0.06, 0.06) * s, y + rng.uniform(-0.04, 0.04) * s, angle,
                     s * rng.uniform(0.055, 0.10), rng.choice(("#3F7A34", "#5A9640", "#7AAE48", "#346B30")))
    return _done(image)


@lru_cache(maxsize=16)
def hut(size, roof="thatch"):
    """A village home on a mud plinth with a thatch or corrugated tin roof."""
    size = max(16, size)
    image, d = _canvas(int(size * 1.34), int(size * 0.96))
    s = size * SS
    ox, oy = image.width / 2, image.height - s * 0.02
    rng = random.Random(f"hut{roof}")

    def p(points, fill):
        d.polygon([(ox + x * s, oy + y * s) for x, y in points], fill=fill)

    def line(points, fill, width):
        d.line([(ox + x * s, oy + y * s) for x, y in points], fill=fill, width=max(1, int(width * s)))

    d.ellipse((ox - s * 0.62, oy - s * 0.045, ox + s * 0.66, oy + s * 0.02), fill=(45, 32, 20, 75))
    p([(-0.52, -0.075), (0.52, -0.075), (0.57, 0.0), (-0.57, 0.0)], "#A87A52")
    line([(-0.52, -0.075), (0.52, -0.075)], "#C79B6E", 0.014)
    wall, side = ("#C9996A", "#AA7D55") if roof == "thatch" else ("#D9CDB4", "#BBAE95")
    p([(-0.46, -0.47), (0.30, -0.47), (0.30, -0.075), (-0.46, -0.075)], wall)
    p([(0.30, -0.47), (0.48, -0.43), (0.48, -0.075), (0.30, -0.075)], side)
    for _ in range(70):  # weathered plaster
        x, y = rng.uniform(-0.45, 0.28), rng.uniform(-0.40, -0.09)
        line([(x, y), (x + rng.uniform(0.008, 0.03), y)], side, 0.006)
    for x in (-0.46, 0.30, 0.48):
        line([(x, -0.47 if x < 0.4 else -0.43), (x, -0.075)], "#6E4A2E", 0.02)
    p([(-0.20, -0.36), (0.0, -0.36), (0.0, -0.075), (-0.20, -0.075)], "#5B3A24")
    p([(-0.18, -0.34), (-0.103, -0.34), (-0.103, -0.08), (-0.18, -0.08)], "#80552F")
    p([(-0.097, -0.34), (-0.02, -0.34), (-0.02, -0.08), (-0.097, -0.08)], "#8D5F36")
    for x in (-0.395, 0.08):
        p([(x, -0.35), (x + 0.135, -0.35), (x + 0.135, -0.22), (x, -0.22)], "#3D2A1D")
        for k in range(1, 4):
            line([(x + k * 0.034, -0.35), (x + k * 0.034, -0.22)], "#8D6A45", 0.009)
        line([(x - 0.012, -0.215), (x + 0.147, -0.215)], "#6E4A2E", 0.018)
    front = [(-0.62, -0.43), (-0.43, -0.73), (0.29, -0.73), (0.40, -0.43)]
    gable = [(0.29, -0.73), (0.62, -0.40), (0.40, -0.43)]
    if roof == "thatch":
        p(front, "#B9953F")
        p(gable, "#94732F")
        for _ in range(620):
            v = rng.random()
            left, right = -0.62 + 0.19 * v, 0.40 - 0.11 * v
            x, y = rng.uniform(left, right), -0.43 - 0.30 * v
            line([(x, y), (x - 0.014, min(-0.405, y + rng.uniform(0.03, 0.075)))],
                 rng.choice(("#D7B65A", "#A27F32", "#E5C974", "#8C6B29")), 0.006)
        line([(-0.44, -0.73), (0.30, -0.73)], "#7A5B24", 0.035)
    else:
        p(front, "#8E9AA2")
        p(gable, "#6D7880")
        for k in range(26):
            a = k / 25
            top, bottom = (-0.43 + 0.72 * a, -0.73), (-0.62 + 1.02 * a, -0.43)
            line([top, bottom], "#B9C4CA" if k % 2 else "#6F7B83", 0.008)
        for _ in range(16):  # rust stains
            v = rng.random()
            x, y = rng.uniform(-0.58 + 0.19 * v, 0.34 - 0.11 * v), -0.45 - 0.24 * v
            line([(x, y), (x - 0.008, y + 0.035)], "#A86B45", 0.012)
        line([(-0.44, -0.73), (0.30, -0.73)], "#5C666D", 0.03)
    line([(-0.62, -0.43), (0.40, -0.43)], "#6B4A26", 0.016)
    return _done(image)


@lru_cache(maxsize=8)
def haystack(size):
    """A conical straw stack around a bamboo pole."""
    size = max(16, size)
    image, d = _canvas(int(size * 0.9), int(size * 1.05))
    s = size * SS
    ox, oy = image.width / 2, image.height - s * 0.01
    rng = random.Random("haystack")
    shape = [(ox + x * s, oy + y * s) for x, y in curve(
        [(-0.34, -0.03), (-0.37, -0.34), (-0.22, -0.66), (0.0, -0.84), (0.22, -0.66), (0.37, -0.34),
         (0.34, -0.03), (0.0, 0.0)])]
    d.line((ox, oy - s * 0.8, ox, oy - s * 1.0), fill="#6E4A2E", width=max(1, int(s * 0.026)))
    d.polygon(shape, fill="#CBA64B")
    for _ in range(720):
        v = rng.random()
        half = 0.35 * math.sqrt(max(0.0, 1 - v ** 1.7))
        x, y = rng.uniform(-half, half), -0.02 - 0.80 * v
        d.line((ox + x * s, oy + y * s, ox + (x * 1.12) * s, oy + min(0.0, y + rng.uniform(0.03, 0.08)) * s),
               fill=rng.choice(("#E8CB72", "#B48F3C", "#D9B75A", "#97742C")), width=max(1, int(s * 0.007)))
    return _done(image)


# ---------------------------------------------------------------- water -------

def water(canvas, top, bottom, t, scroll_x=0.0, colors=("#A9D4E4", "#4F97BC", "#2F7096")):
    """Deepening water with drifting ripples and glints."""
    w, h = canvas.size
    u = min(w, h)
    top, bottom = int(top), int(bottom)
    canvas.paste(vertical((w, bottom - top), [(0, colors[0]), (0.45, colors[1]), (1, colors[2])]), (0, top))
    d = ImageDraw.Draw(canvas, "RGBA")
    rng = random.Random("ripples")
    for i in range(120):
        p = rng.random()
        y = top + (bottom - top) * p
        length = u * (0.012 + 0.07 * p) * rng.uniform(0.6, 1.4)
        x = (rng.random() * w + t * u * (0.012 + 0.05 * p) - scroll_x) % (w + length) - length
        y += math.sin(t * 2.2 + i) * u * 0.002
        light = i % 3
        d.line((x, y, x + length * 0.5, y - u * 0.0022, x + length, y),
               fill=(224, 244, 250, int(60 + 90 * p)) if light else (22, 70, 100, int(45 + 60 * p)),
               width=max(1, int(u * (0.0016 + 0.0022 * p))))
    for i in range(34):  # sun glitter
        x = w * 0.82 + rng.gauss(0, u * 0.07)
        y = top + (bottom - top) * rng.random()
        glint = max(0.0, math.sin(t * 3.4 + i * 1.9))
        r = u * 0.006 * glint
        d.line((x - r, y, x + r, y), fill=(255, 251, 222, int(220 * glint)), width=max(1, int(u * 0.003)))


def reflect(canvas, waterline, depth, t, strength=0.35):
    """Mirror whatever stands above `waterline` into the water, broken by waves."""
    w, h = canvas.size
    u = min(w, h)
    waterline, depth = int(waterline), int(depth)
    if depth < 2 or waterline - depth < 0:
        return
    mirror = canvas.crop((0, waterline - depth, w, waterline)).transpose(Image.Transpose.FLIP_TOP_BOTTOM)
    band = max(2, int(u * 0.007))
    for row, y in enumerate(range(0, depth, band)):
        piece = mirror.crop((0, y, w, min(depth, y + band)))
        shift = int(math.sin(t * 2.4 + row * 0.9) * u * 0.006 * (0.4 + y / depth))
        fade = strength * (1 - y / depth * 0.75)
        under = canvas.crop((shift, waterline + y, w + shift, waterline + y + piece.height))
        canvas.paste(Image.blend(under, piece, fade), (shift, waterline + y))


def reeds(d, x, y, u, t, seed):
    rng = random.Random(f"reeds{seed}")
    for _ in range(16):
        root = x + rng.uniform(-0.055, 0.055) * u
        height = u * rng.uniform(0.04, 0.11)
        sway = math.sin(t * 1.5 + root) * height * 0.07
        tip = (root + rng.uniform(-0.3, 0.3) * height + sway, y - height)
        d.line((root, y, (root + tip[0]) / 2, y - height * 0.6, *tip), fill=rng.choice(("#3E7336", "#5C9240", "#7BA648")),
               width=max(1, int(u * 0.0045)), joint="curve")
        if rng.random() < 0.22:
            d.ellipse((tip[0] - u * 0.005, tip[1] - u * 0.016, tip[0] + u * 0.005, tip[1] + u * 0.006), fill="#6B4527")
