"""Ready-made layered backgrounds and props, sized to any frame."""
from __future__ import annotations

import math
import random
from PIL import Image, ImageDraw

import nature
from animals import draw_animal

NAMES = ("park", "village", "river", "room", "classroom", "city", "night", "field", "forest", "beach", "market")
OUTDOOR = tuple(n for n in NAMES if n not in ("room", "classroom"))
PROPS = ("tree", "house", "cloud", "sun", "moon", "boat", "bird", "table", "book", "ball", "flower")
GROUND = 0.80  # characters stand best with y between GROUND*height and 0.95*height


def _gradient(size, top, bottom):
    ramp = Image.new("RGB", (1, 256))
    a, b = Image.new("RGB", (1, 1), top).getpixel((0, 0)), Image.new("RGB", (1, 1), bottom).getpixel((0, 0))
    for i in range(256):
        ramp.putpixel((0, i), tuple(round(a[k] + (b[k] - a[k]) * i / 255) for k in range(3)))
    return ramp.resize(size, Image.Resampling.BILINEAR).convert("RGBA")


def draw_prop(d, kind, x, y, s, t=0.0, color=None):
    """Draw prop `kind` of size `s`; (x, y) is its base (centre for sky objects)."""
    def e(cx, cy, rx, ry, fill):
        d.ellipse((x + (cx - rx) * s, y + (cy - ry) * s, x + (cx + rx) * s, y + (cy + ry) * s), fill=fill)

    def r(x0, y0, x1, y1, fill, radius=0.0):
        d.rounded_rectangle((x + x0 * s, y + y0 * s, x + x1 * s, y + y1 * s), radius=radius * s, fill=fill)

    def p(points, fill):
        d.polygon([(x + a * s, y + b * s) for a, b in points], fill=fill)

    if kind == "tree":
        sway = math.sin(t * 1.3 + x) * 0.012
        p([(-0.11, 0.0), (-0.055, -0.06), (-0.04, -0.52), (0.04, -0.52), (0.055, -0.06), (0.12, 0.0)], "#7A5230")
        for bx, by in ((-0.2, -0.62), (0.2, -0.64), (0.02, -0.76)):
            d.line([(x, y - 0.42 * s), (x + bx * s, y + by * s)], fill="#7A5230", width=max(1, int(s * 0.035)))
        tone = nature.rgb(color or "#3F8C50")
        tones = (nature.mix(tone, (10, 35, 25), 0.4), tone, nature.mix(tone, (214, 232, 120), 0.45))
        leaves = random.Random(17)
        for cx, cy, rx, ry in ((-0.21, -0.60, 0.21, 0.16), (0.22, -0.62, 0.21, 0.16),
                               (-0.09, -0.80, 0.22, 0.17), (0.11, -0.78, 0.22, 0.17), (0.0, -0.65, 0.20, 0.14)):
            nature.foliage(d, leaves, x + (cx + sway) * s, y + cy * s, rx * s, ry * s, s, tones, 46)
    elif kind == "house":
        wall = color or "#F3D9B1"
        # Front facade and a narrow shaded side wall establish a readable corner.
        p([(-0.42, -0.5), (0.34, -0.5), (0.34, 0.0), (-0.42, 0.0)], wall)
        p([(0.34, -0.5), (0.48, -0.44), (0.48, -0.015), (0.34, 0.0)], "#C7A982")
        # Layered roof planes, dark eaves and a restrained highlight add thickness.
        p([(-0.55, -0.48), (-0.02, -0.9), (0.55, -0.48), (0.46, -0.45), (-0.02, -0.81)], "#8F3F32")
        p([(-0.55, -0.48), (-0.02, -0.9), (-0.02, -0.81), (-0.46, -0.46)], "#A94B39")
        p([(-0.02, -0.9), (0.55, -0.48), (0.46, -0.45), (-0.02, -0.81)], "#C66A4C")
        d.line([(x - 0.52 * s, y - 0.48 * s), (x - 0.02 * s, y - 0.875 * s),
                (x + 0.52 * s, y - 0.48 * s)], fill="#E39A72", width=max(1, int(s * 0.018)))
        # Door has a recessed frame, panel and small handle.
        r(-0.105, -0.31, 0.075, 0.0, "#68452F", 0.012)
        r(-0.085, -0.29, 0.055, -0.01, "#8B5B3C", 0.008)
        e(0.025, -0.15, 0.009, 0.009, "#E8C77D")
        # Recessed windows with frames, mullions and projecting sills.
        for wx in (-0.28, 0.22):
            r(wx - 0.105, -0.39, wx + 0.105, -0.18, "#76533D", 0.012)
            r(wx - 0.087, -0.37, wx + 0.087, -0.2, "#8EC9E8", 0.006)
            d.line([(x + wx * s, y - 0.37 * s), (x + wx * s, y - 0.2 * s)],
                   fill="#F5E8D3", width=max(1, int(s * 0.012)))
            d.line([(x + (wx - 0.087) * s, y - 0.285 * s),
                    (x + (wx + 0.087) * s, y - 0.285 * s)],
                   fill="#F5E8D3", width=max(1, int(s * 0.012)))
            r(wx - 0.12, -0.17, wx + 0.12, -0.145, "#E8D0AA", 0.008)
        # A darker plinth separates the wall from the ground.
        r(-0.43, -0.025, 0.49, 0.015, "#8B7158", 0.008)
    elif kind == "cloud":
        for cx, cy, rr in ((-0.25, 0.03, 0.18), (0.0, -0.06, 0.25), (0.26, 0.02, 0.2)):
            e(cx, cy, rr, rr * 0.75, color or "#FFFFFF")
        r(-0.4, 0.02, 0.42, 0.17, color or "#FFFFFF", 0.07)
    elif kind == "sun":
        e(0, 0, 0.62, 0.62, (255, 214, 102, 70))
        e(0, 0, 0.45, 0.45, color or "#FFD35A")
    elif kind == "moon":
        e(0, 0, 0.6, 0.6, (230, 236, 255, 40))
        e(0, 0, 0.4, 0.4, color or "#F4F1DE")
        e(-0.12, -0.08, 0.08, 0.08, "#E1DCC4")
        e(0.14, 0.12, 0.06, 0.06, "#E1DCC4")
    elif kind == "boat":
        # A deshi nouka: long crescent hull, pointed raised ends, lapped planks.
        dy = math.sin(t * 2 + x) * 0.012

        def hull(points, fill):
            p([(a, b + dy) for a, b in points], fill)

        def seam(points, fill, width):
            d.line([(x + a * s, y + (b + dy) * s) for a, b in points], fill=fill,
                   width=max(1, int(s * width)), joint="curve")

        hull(nature.curve([(-0.62, -0.27), (-0.44, -0.10), (-0.24, 0.035), (0.0, 0.055), (0.24, 0.035),
                           (0.44, -0.10), (0.62, -0.27), (0.34, -0.135), (0.0, -0.115), (-0.34, -0.135)]), "#4D3527")
        hull(nature.curve([(-0.57, -0.235), (-0.40, -0.095), (-0.22, -0.005), (0.0, 0.012), (0.22, -0.005),
                           (0.40, -0.095), (0.57, -0.235), (0.32, -0.13), (0.0, -0.11), (-0.32, -0.13)]),
             color or "#A66D3F")
        for rise, reach in ((-0.075, 0.38), (-0.04, 0.32)):
            seam([(-reach, rise - 0.02), (-reach * 0.55, rise + 0.012), (0.0, rise + 0.02),
                  (reach * 0.55, rise + 0.012), (reach, rise - 0.02)], "#70472F", 0.012)
        seam([(-0.60, -0.258), (-0.34, -0.135), (0.0, -0.112), (0.34, -0.135), (0.60, -0.258)], "#D8A875", 0.028)
        for rib in (-0.27, -0.09, 0.09, 0.27):
            seam([(rib, -0.11), (rib * 1.04, -0.02)], "#70472F", 0.012)
        r(-0.20, -0.128 + dy, -0.12, -0.10 + dy, "#5C402E", 0.006)
        r(0.12, -0.128 + dy, 0.20, -0.10 + dy, "#5C402E", 0.006)
    elif kind == "bird":
        flap = math.sin(t * 9 + x) * 0.18
        d.line([(x - 0.4 * s, y - flap * s), (x, y), (x + 0.4 * s, y - flap * s)],
               fill=color or "#33404F", width=max(2, int(s * 0.06)), joint="curve")
    elif kind == "table":
        r(-0.5, -0.42, 0.5, -0.33, color or "#9A6A43", 0.02)
        for lx in (-0.42, 0.36):
            r(lx, -0.34, lx + 0.06, 0.0, "#7A5234")
    elif kind == "book":
        p([(-0.4, -0.22), (0.0, -0.12), (0.0, 0.04), (-0.4, -0.06)], color or "#D9485F")
        p([(0.4, -0.22), (0.0, -0.12), (0.0, 0.04), (0.4, -0.06)], "#F7F1E3")
    elif kind == "ball":
        e(0, -0.25, 0.25, 0.25, color or "#E4572E")
        e(-0.08, -0.33, 0.07, 0.07, "#FFD7C9")
    elif kind == "flower":
        r(-0.02, -0.4, 0.02, 0.0, "#3C7A47")
        for k in range(5):
            ang = k * math.tau / 5
            e(math.cos(ang) * 0.1, -0.45 + math.sin(ang) * 0.1, 0.09, 0.09, color or "#F06BA8")
        e(0, -0.45, 0.07, 0.07, "#FFD35A")
    else:
        raise ValueError(f"Unknown prop: {kind}")


def _boatman(d, x, y, s, t):
    """A standing majhi in lungi and gamcha, pushing with a long bamboo pole."""
    push = math.sin(t * 1.4) * 0.035

    def pt(a, b):
        return (x + a * s, y + b * s)

    def limb(points, fill, width):
        d.line([pt(*p) for p in points], fill=fill, width=max(1, int(width * s)), joint="curve")

    limb([(0.20 + push, -0.50), (-0.02 - push, 0.14)], "#8A6B3C", 0.014)
    limb([(-0.015, -0.07), (-0.02, 0.0)], "#9C6A47", 0.026)
    limb([(0.045, -0.07), (0.055, 0.0)], "#8D5E3F", 0.026)
    d.polygon([pt(-0.045, -0.17), pt(0.055, -0.17), pt(0.075, -0.05), pt(-0.055, -0.05)], fill="#3F6E8C")
    for k in (-0.02, 0.025):
        limb([(k, -0.165), (k * 1.4, -0.055)], "#7FA8BE", 0.008)
    d.polygon([pt(-0.042, -0.29), pt(0.045, -0.29), pt(0.052, -0.165), pt(-0.044, -0.165)], fill="#E8E2D2")
    limb([(-0.03, -0.265), (0.04 + push, -0.22), (0.105 + push * 0.8, -0.285)], "#9C6A47", 0.022)
    limb([(0.03, -0.27), (0.085 + push, -0.30), (0.135 + push, -0.34)], "#AB7650", 0.022)
    limb([(-0.04, -0.285), (0.045, -0.225)], "#C4463C", 0.022)
    d.ellipse((*pt(-0.033, -0.365), *pt(0.037, -0.29)), fill="#AB7650")
    d.chord((*pt(-0.038, -0.375), *pt(0.042, -0.31)), 180, 360, fill="#C4463C")
    d.ellipse((*pt(0.014, -0.335), *pt(0.024, -0.322)), fill="#2A1E1C")


def draw_environment(frame, name, t, scroll=0.0, dark=0.0):
    """Paint preset `name`. `scroll` pans with parallax; `dark` 0..1 swaps sun for moon."""
    if name not in NAMES:
        raise ValueError(f"Unsupported environment: {name}. Choose one of {', '.join(NAMES)}")
    w, h = frame.size
    u = min(w, h)
    g = h * GROUND
    rng = random.Random(name)  # deterministic so nothing flickers
    skies = {"park": ("#7CC6F2", "#DDF3FF"), "village": ("#F6B977", "#FDECC8"), "river": ("#76B7E5", "#E8F6FA"),
             "room": ("#F2DCC2", "#E8C9A8"), "classroom": ("#DDEBDD", "#C9DCCB"), "city": ("#6FA8D8", "#CFE6F5"),
             "night": ("#0B1230", "#34416F"), "field": ("#8ACBF0", "#E9F6FF"), "forest": ("#9BD3D0", "#E4F3DC"),
             "beach": ("#5DB7EA", "#D7F1FA"), "market": ("#F3C98B", "#FDF0D5")}
    # Draw on RGB so translucent shapes blend instead of punching holes in alpha.
    night_time = name == "night" or (name in OUTDOOR and dark > 0.5)
    sky = skies[name]
    stops = [(0, sky[0]), (GROUND, sky[1]), (1, sky[1])]
    if name in OUTDOOR and name != "night":  # deeper zenith, hazy horizon
        zenith = nature.mix(nature.rgb(sky[0]), (45, 108, 196), 0.34)
        stops = [(0, zenith), (0.28, sky[0]), (0.58, sky[1]), (1, sky[1])]
    elif name == "night":
        stops = [(0, "#050A1F"), (0.4, "#121B44"), (GROUND, "#3D4A7C"), (1, "#3D4A7C")]
    if night_time and name != "night":  # warm day skies must cool to blue before grading
        cool = min(1.0, (dark - 0.5) * 2)
        night_sky_tones = ((0, (70, 100, 190)), (0.28, (105, 135, 215)), (0.58, (165, 185, 240)), (1, (165, 185, 240)))
        stops = [(p, nature.mix(nature.rgb(c), tone, cool)) for (p, c), (_, tone) in zip(stops, night_sky_tones)]
    canvas = nature.vertical(frame.size, [(p, c if isinstance(c, str) else "#%02X%02X%02X" % tuple(c)) for p, c in stops])
    d = ImageDraw.Draw(canvas, "RGBA")

    def at(x, depth=1.0, span=1.4):
        """Screen x of scenery at world x; nearer layers (depth 1) move fastest."""
        return (x - scroll * depth + w * (span - 1) / 2) % (w * span) - w * (span - 1) / 2

    def clouds():
        for i in range(4):
            width = int(u * (0.30 + 0.09 * ((i * 3) % 4)))
            cx = (w * (0.08 + 0.33 * i) + rng.random() * w * 0.1 + t * (5 + i * 2.5) - scroll * 0.08) % (w * 1.5) - w * 0.25
            puff = nature.cloud(width, i)
            nature.paste(canvas, puff, cx - puff.width / 2, h * (0.05 + 0.085 * (i % 3)))

    def sky_light():
        if not night_time:  # the moon is painted with the stars
            nature.sun(canvas, w * 0.82, h * 0.13, u * 0.058)

    def ridges(base):
        """Hazy far hills and a nearer tree line behind the ground."""
        nature.draw_ridge(canvas, scroll * 0.12, base - u * 0.14, u * 0.035, 1, "#A9C9C6", "#B9D6C8")
        nature.draw_ridge(canvas, scroll * 0.22, base - u * 0.075, u * 0.018, 2, "#6FA37A", "#8FBC86", u * 0.03)
        nature.draw_ridge(canvas, scroll * 0.34, base - u * 0.02, u * 0.01, 3, "#4C8552", "#6A9E5E", u * 0.024)

    def stand(sprite, x, y):
        nature.paste_base(canvas, sprite, x, y)

    def leaning(sprite, x, y):
        """A tall plant whose crown sways a little in the wind."""
        angle = math.sin(t * 1.1 + x) * 0.5
        turned = sprite.rotate(angle, resample=Image.Resampling.BICUBIC, center=(sprite.width / 2, sprite.height))
        stand(turned, x, y)

    def wader(kind, x, y, size, facing, paint=None, walk=False):
        """Small background poultry drawn from the animal rig."""
        layer = Image.new("RGBA", frame.size, (0, 0, 0, 0))
        obj = {"name": kind, "x": x, "y": y, "size": size, "facing": facing, "walk": walk}
        if paint:
            obj["color"] = paint
        draw_animal(layer, obj, t + x % 3)
        nature.paste(canvas, layer, 0, 0)

    def swim(x, y, size, facing, paint):
        """A duck floating: body cut at the waterline, with wake rings."""
        layer = Image.new("RGBA", frame.size, (0, 0, 0, 0))
        bob = math.sin(t * 2.2 + x) * u * 0.002
        draw_animal(layer, {"name": "duck", "x": x, "y": y + size * 0.12 + bob, "size": size,
                            "facing": facing, "color": paint}, t + x % 3)
        layer.paste((0, 0, 0, 0), (0, int(y), w, h))
        for k in (1, 2):
            rx = size * (0.30 + 0.17 * k + 0.03 * math.sin(t * 3 + k))
            d.arc((x - rx, y - rx * 0.16, x + rx, y + rx * 0.16), 10, 170,
                  fill=(232, 248, 252, 150 - 40 * k), width=max(1, int(u * 0.0025)))
        nature.paste(canvas, layer, 0, 0)

    open_country = name in ("park", "village", "river", "field", "market", "forest", "beach")
    if open_country or name == "city":
        sky_light()
        clouds()
    elif name == "night":
        for i in range(3):  # thin moonlit wisps
            puff = nature.cloud(int(u * 0.42), i + 9).copy()
            puff.putalpha(puff.getchannel("A").point(lambda v: v // 6))
            nature.paste(canvas, puff, (w * (0.05 + 0.4 * i) + t * 4) % (w * 1.3) - w * 0.2, h * (0.1 + 0.08 * i))
    sky_only = canvas.copy()
    d = ImageDraw.Draw(canvas, "RGBA")

    if name in ("park", "village", "field", "market"):
        ridges(g - u * 0.07)
    if name == "park":
        nature.draw_ground(canvas, g - u * 0.075, scroll, "#86B765", "#5B9A45", "#3F7A36", "#8EC256", "park")
        px = at(w * 0.5, 1.0, 2.0)
        nature.paste(canvas, nature.path(w, h, int(g - u * 0.075), u, 0.09, "park", "#DCC596", "#B59A68"),
                     px - w / 2, 0)
        for x, seed in ((0.07, 1), (0.93, 2)):
            leaning(nature.tree(int(u * 0.46), seed), at(w * x), g + u * 0.02)
        stand(nature.tree(int(u * 0.20), 3), at(w * 0.30, 0.6), g - u * 0.04)
        d = ImageDraw.Draw(canvas, "RGBA")
        nature.tufts(d, w, u, g + u * 0.02, h, 95, t, scroll, "park",
                     flowers=("#F06BA8", "#FFFFFF", "#FF8C42", "#C69AF0"))
    elif name == "village":
        horizon = g - u * 0.085
        nature.draw_ground(canvas, horizon, scroll, "#9DBB62", "#6E9C45", "#4E7F35", "#A8C558", "village")
        d = ImageDraw.Draw(canvas, "RGBA")
        # Winding dirt road into the distance.
        nature.paste(canvas, nature.path(w, h, int(horizon), u, 0.13, "village"), at(w * 0.5, 1.0, 2.0) - w / 2, 0)
        # Pond with a reflective surface and ducks.
        pw, py = u * 0.21, g - u * 0.015
        px = at(w * 0.69, 0.85, 1.6)
        d.ellipse((px - pw * 1.1, py - u * 0.052, px + pw * 1.1, py + u * 0.038), fill="#7C8F4A")
        d.ellipse((px - pw, py - u * 0.044, px + pw, py + u * 0.031), fill="#4F8FA8")
        d.ellipse((px - pw * 0.82, py - u * 0.036, px + pw * 0.7, py + u * 0.008), fill="#7FB6C6")
        for i in range(9):
            rx = px - pw * 0.7 + (i * pw * 0.37 + t * u * 0.02) % (pw * 1.3)
            ry = py - u * 0.022 + (i % 3) * u * 0.018
            d.line((rx, ry, rx + u * 0.03, ry), fill=(235, 250, 252, 135), width=max(1, int(u * 0.0025)))
        swim(px - pw * 0.34 + math.sin(t * 0.4) * u * 0.035, py + u * 0.002, u * 0.085, 1, "#F6F3EA")
        swim(px + pw * 0.38 + math.sin(t * 0.33) * u * 0.03, py + u * 0.02, u * 0.085, -1, "#8A6A4A")
        d = ImageDraw.Draw(canvas, "RGBA")
        nature.reeds(d, px - pw * 1.02, py + u * 0.02, u, t, 1)
        nature.reeds(d, px + pw * 0.96, py + u * 0.008, u, t, 2)
        leaning(nature.bamboo(int(u * 0.50), 1), at(w * 0.375, 0.6), g - u * 0.055)
        leaning(nature.palm(int(u * 0.62), 2), at(w * 0.60, 0.6), g - u * 0.06)
        leaning(nature.palm(int(u * 0.52), 5), at(w * 0.655, 0.6), g - u * 0.058)
        leaning(nature.tree(int(u * 0.42), 4), at(w * 0.95), g - u * 0.025)
        stand(nature.hut(int(u * 0.33), "tin"), at(w * 0.875), g - u * 0.045)
        leaning(nature.banana(int(u * 0.23), 1), at(w * 0.035), g - u * 0.02)
        stand(nature.hut(int(u * 0.40), "thatch"), at(w * 0.19), g + u * 0.008)
        stand(nature.haystack(int(u * 0.20)), at(w * 0.335), g - u * 0.008)
        # A hen leading her chicks in the yard.
        stroll = math.sin(t * 0.35) * u * 0.05
        heading = 1 if math.cos(t * 0.35) > 0 else -1
        wader("hen", at(w * 0.43) + stroll, g - u * 0.004, u * 0.10, heading, walk=True)
        for k in range(3):
            wader("chick", at(w * 0.43) + stroll - heading * u * (0.055 + 0.03 * k), g + u * (0.004 + 0.008 * (k % 2)),
                  u * 0.085, heading, walk=True)
        d = ImageDraw.Draw(canvas, "RGBA")
        nature.tufts(d, w, u, g + u * 0.035, h, 55, t, scroll, "village", flowers=("#FFFFFF", "#F6C33F"))
    elif name == "river":
        shore, bank = g - u * 0.33, g - u * 0.055
        nature.draw_ridge(canvas, scroll * 0.1, shore - u * 0.085, u * 0.03, 4, "#A4C4CC", "#B7D5D0")
        nature.draw_ridge(canvas, scroll * 0.2, shore - u * 0.025, u * 0.012, 5, "#4F8760", "#6C9E68", u * 0.032)
        for x, kind in ((0.12, "palm"), (0.17, "palm"), (0.45, "hut"), (0.90, "bamboo")):
            if kind == "palm":
                leaning(nature.palm(int(u * (0.26 if x < 0.15 else 0.21)), int(x * 100)), at(w * x, 0.25), shore + 2)
            elif kind == "hut":
                stand(nature.hut(int(u * 0.11), "tin"), at(w * x, 0.25), shore + 2)
            else:
                leaning(nature.bamboo(int(u * 0.2), 3), at(w * x, 0.25), shore + 2)
        nature.water(canvas, shore, bank, t, scroll * 0.5)
        nature.reflect(canvas, shore, min(int(u * 0.13), int(bank - shore)), t, 0.4)
        d = ImageDraw.Draw(canvas, "RGBA")
        d.line((0, shore, w, shore), fill=(70, 96, 66, 190), width=max(1, int(u * 0.006)))
        # A distant sailing boat.
        sx, sy = at(w * 0.30 + t * u * 0.006, 0.3), shore + u * 0.045
        d.polygon([(sx - u * 0.052, sy - u * 0.012), (sx + u * 0.052, sy - u * 0.012),
                   (sx + u * 0.03, sy + u * 0.006), (sx - u * 0.03, sy + u * 0.006)], fill="#5E4331")
        d.line((sx, sy - u * 0.01, sx, sy - u * 0.105), fill="#4A3426", width=max(1, int(u * 0.005)))
        d.polygon([(sx + u * 0.004, sy - u * 0.102), (sx + u * 0.048, sy - u * 0.06),
                   (sx + u * 0.042, sy - u * 0.028), (sx + u * 0.004, sy - u * 0.024)], fill="#D9785A")
        d.line((sx - u * 0.07, sy + u * 0.012, sx + u * 0.07, sy + u * 0.012), fill=(225, 244, 250, 130))
        # The country boat, its boatman and reflection.
        boat_x = w * 0.72 - scroll * 0.1 + math.sin(t * 0.35) * w * 0.025
        boat_x = min(max(boat_x, u * 0.21), w - u * 0.21)
        boat_y, size = g - u * 0.165, u * 0.32
        for k, (half, alpha) in enumerate(((0.46, 105), (0.36, 75), (0.24, 55), (0.13, 40))):
            ry = boat_y + size * (0.085 + 0.055 * k)
            shift = math.sin(t * 2.4 + k) * u * 0.006
            d.line((boat_x - size * half + shift, ry, boat_x + size * half + shift, ry),
                   fill=(52, 44, 40, alpha), width=max(2, int(size * 0.035)))
        draw_prop(d, "boat", boat_x, boat_y, size, t)
        _boatman(d, boat_x + size * 0.27, boat_y - size * 0.11 + math.sin(t * 2 + boat_x) * 0.012 * size, size, t)
        swim((w * 0.16 + t * u * 0.014 - scroll * 0.6) % (w * 1.2) - w * 0.1, bank - u * 0.055, u * 0.105, 1, "#F6F3EA")
        swim((w * 0.16 + t * u * 0.014 - u * 0.11 - scroll * 0.6) % (w * 1.2) - w * 0.1, bank - u * 0.035,
             u * 0.095, 1, "#8A6A4A")
        nature.draw_ground(canvas, bank, scroll, "#7FA651", "#5E9043", "#3F7233", "#98BF52", "river")
        d = ImageDraw.Draw(canvas, "RGBA")
        d.line([(i * w / 32, bank + math.sin(i * 1.7 + scroll / w * 9) * u * 0.004) for i in range(33)],
               fill="#8A6A45", width=max(2, int(u * 0.012)))
        for i, x in enumerate((0.04, 0.27, 0.55, 0.93)):
            nature.reeds(d, at(w * x), bank + u * 0.012, u, t, i + 3)
        nature.tufts(d, w, u, g + u * 0.02, h, 75, t, scroll, "river", flowers=("#FFFFFF", "#F06BA8"))
    elif name == "field":  # paddy field
        horizon = g - u * 0.09
        nature.draw_ground(canvas, horizon, scroll, "#B9C266", "#B4A83F", "#7F9A35", "#E2CF62", "field", 1.5)
        stand(nature.hut(int(u * 0.15), "thatch"), at(w * 0.12, 0.5), g - u * 0.07)
        leaning(nature.palm(int(u * 0.36), 7), at(w * 0.22, 0.5), g - u * 0.072)
        leaning(nature.tree(int(u * 0.28), 6), at(w * 0.88, 0.5), g - u * 0.065)
        d = ImageDraw.Draw(canvas, "RGBA")
        grains = random.Random("grain")
        for row in range(9):
            y = g - u * 0.05 + (h - g + u * 0.07) * (row / 8) ** 1.3
            tall = u * (0.022 + 0.006 * row)
            gap = u * (0.022 + 0.0025 * row)
            leaf = ("#6E9B3A", "#86AE3F", "#9DB443")[row % 3]
            for i in range(int(w / gap) + 2):
                x = (i * gap + row * 7 - scroll * (0.5 + row / 16)) % (w + gap) - gap / 2
                sway = math.sin(t * 2 + i * 0.35 + row) * tall * 0.16
                for way in (-0.45, -0.1, 0.3, 0.55):
                    tip = (x + way * tall + sway, y - tall * grains.uniform(0.75, 1.15))
                    d.line((x, y, x + way * tall * 0.3 + sway * 0.4, y - tall * 0.75, *tip), fill=leaf,
                           width=max(1, int(u * 0.0035)), joint="curve")
                if i % 2 == row % 2:  # drooping ripe grain
                    hx, hy = x + sway + tall * 0.3, y - tall * 0.95
                    for k in range(4):
                        d.ellipse((hx + k * tall * 0.07, hy + k * tall * 0.08,
                                   hx + k * tall * 0.07 + tall * 0.11, hy + k * tall * 0.08 + tall * 0.08),
                                  fill="#E5BF4B")
    elif name == "market":  # village haat
        nature.draw_ground(canvas, g - u * 0.03, scroll, "#C4A06B", "#CBA471", "#9C7A4C", "#E3C593", "market", 0.45)
        for x, seed in ((0.02, 8), (0.34, 9), (0.66, 10), (0.99, 11)):
            leaning(nature.tree(int(u * 0.42), seed), at(w * x, 0.5), g - u * 0.03)
        d = ImageDraw.Draw(canvas, "RGBA")
        for i, x in enumerate((0.14, 0.5, 0.86)):
            cx, half = at(w * x, 0.7), u * 0.17
            top_y, canopy_y, counter_y = g - u * 0.4, g - u * 0.3, g - u * 0.1
            # Ground shadow and rear supports give each stall a stable footprint.
            d.ellipse((cx - half * 1.05, g - u * 0.018, cx + half * 1.05, g + u * 0.018),
                      fill=(65, 48, 35, 55))
            for px in (cx - half * 0.85, cx + half * 0.85):
                d.rectangle((px - u * 0.008, top_y, px + u * 0.008, g), fill="#62452F")
                d.line((px - u * 0.003, top_y, px - u * 0.003, g - u * 0.02),
                       fill="#A77B52", width=max(1, int(u * 0.004)))
            # Sloped canopy roof with alternating cloth panels and a front valance.
            d.polygon([(cx - half, canopy_y), (cx + half, canopy_y),
                       (cx + half * 0.82, top_y), (cx - half * 0.82, top_y)],
                      fill="#8E5147")
            for k in range(6):
                left = cx - half + k * half / 3
                right = left + half / 3
                ridge_left = cx - half * 0.82 + k * half * 0.2733
                ridge_right = ridge_left + half * 0.2733
                panel = ("#D9534F", "#F7F1E3")[(k + i) % 2]
                d.polygon([(left, canopy_y), (right, canopy_y),
                           (ridge_right, top_y), (ridge_left, top_y)], fill=panel)
            d.line((cx - half, canopy_y, cx + half, canopy_y), fill="#6F3D35",
                   width=max(1, int(u * 0.012)))
            # Short scalloped valance hangs below the front edge.
            for k in range(6):
                vx = cx - half + (k + 0.5) * half / 3
                d.ellipse((vx - half * 0.075, canopy_y - u * 0.002,
                           vx + half * 0.075, canopy_y + u * 0.025),
                          fill=("#D9534F", "#F7F1E3")[(k + i) % 2])
            # Recessed stall interior, counter fascia and a highlighted timber top.
            d.rectangle((cx - half * 0.82, canopy_y + u * 0.018,
                         cx + half * 0.82, counter_y), fill="#76513A")
            d.rectangle((cx - half * 0.9, counter_y - u * 0.018,
                         cx + half * 0.9, counter_y + u * 0.045), fill="#765039")
            d.line((cx - half * 0.9, counter_y - u * 0.018,
                    cx + half * 0.9, counter_y - u * 0.018),
                   fill="#D1A16A", width=max(1, int(u * 0.012)))
            # Separate produce baskets and fruit with small highlight glints.
            for k in range(3):
                bx = cx - half * 0.62 + k * half * 0.62
                d.rounded_rectangle((bx - u * 0.032, counter_y - u * 0.075,
                                     bx + u * 0.032, counter_y - u * 0.012),
                                    radius=max(1, int(u * 0.008)), fill="#A87845")
                for j in range(4):
                    fx = bx - u * 0.023 + j * u * 0.015
                    fy = counter_y - u * (0.055 + (j % 2) * 0.012)
                    fruit = ("#E4572E", "#F2B134", "#6FA356")[(j + k + i) % 3]
                    rr = u * 0.012
                    d.ellipse((fx - rr, fy - rr, fx + rr, fy + rr), fill=fruit)
                    d.ellipse((fx - rr * 0.45, fy - rr * 0.65,
                               fx + rr * 0.05, fy - rr * 0.15), fill="#F9DCA0")
            # Front apron and feet make the counter read as a solid object.
            d.rectangle((cx - half * 0.82, counter_y + u * 0.045,
                         cx + half * 0.82, g - u * 0.015), fill="#684832")
            for px in (cx - half * 0.72, cx + half * 0.72):
                d.rectangle((px - u * 0.009, g - u * 0.12, px + u * 0.009, g),
                            fill="#5B402E")
    elif name == "forest":
        for depth, base, haze, size in ((0.15, g - u * 0.17, (120, 174, 160), 0.30),
                                        (0.3, g - u * 0.09, (84, 145, 112), 0.40),
                                        (0.5, g - u * 0.02, (60, 122, 80), 0.52)):
            nature.draw_ridge(canvas, scroll * depth, base, u * 0.012, int(depth * 100), "#%02X%02X%02X" % haze,
                              "#%02X%02X%02X" % nature.mix(haze, (30, 60, 40), 0.35), u * 0.02)
            for i in range(9):
                stand(nature.tree(int(u * size * (0.85 + 0.1 * (i % 3))), i % 4, haze),
                      at(w * i / 6.5 + rng.uniform(-u, u) * 0.04, depth), base + u * 0.035)
        nature.draw_ground(canvas, g - u * 0.03, scroll, "#4E7F45", "#3A6438", "#264D2B", "#6E9C45", "forest")
        for x, seed in ((0.03, 12), (0.97, 13)):
            stand(nature.tree(int(u * 0.78), seed, (47, 108, 66)), at(w * x), g + u * 0.06)
        d = ImageDraw.Draw(canvas, "RGBA")
        for i in range(3):  # shafts of light through the canopy
            x = w * (0.3 + 0.2 * i) - scroll * 0.2
            d.polygon([(x, 0), (x + u * 0.06, 0), (x - u * 0.12, g), (x - u * 0.24, g)], fill=(255, 250, 200, 22))
        nature.tufts(d, w, u, g + u * 0.01, h, 90, t, scroll, "forest", flowers=("#FFFFFF", "#F2B134"))
    elif name == "beach":
        sea, sand = g - u * 0.30, g - u * 0.11
        nature.water(canvas, sea, sand + u * 0.02, t, scroll * 0.3, ("#A5DCEB", "#3D9FC6", "#1F729B"))
        d = ImageDraw.Draw(canvas, "RGBA")
        draw_prop(d, "boat", at(w * 0.72 + t * 8, 0.3), sea + u * 0.075, u * 0.14, t)
        nature.draw_ground(canvas, sand, scroll, "#D9BE85", "#EFD9A2", "#C9AA70", "#FBEBC2", "beach", 0.35)
        d = ImageDraw.Draw(canvas, "RGBA")

        def surf(base, swell, alpha, width):
            pts = [(i * w / 48, base + math.sin(i * 0.55 + t * 1.6) * swell + math.sin(i * 0.23 - t) * swell)
                   for i in range(49)]
            d.line(pts, fill=(246, 253, 255, alpha), width=width, joint="curve")
            return pts

        wash = surf(sand + u * 0.006 + math.sin(t * 1.6) * u * 0.008, u * 0.004, 235, max(2, int(u * 0.011)))
        d.polygon(wash + [(w, sand + u * 0.035), (0, sand + u * 0.035)], fill=(150, 120, 80, 70))
        surf(sand - u * 0.028 + math.sin(t * 1.6 + 1) * u * 0.006, u * 0.005, 160, max(1, int(u * 0.006)))
        for x, seed in ((0.06, 14), (0.95, 15)):
            leaning(nature.palm(int(u * 0.58), seed), at(w * x), g - u * 0.02)
        d = ImageDraw.Draw(canvas, "RGBA")
        for i in range(70):
            x, y = at(rng.random() * w), rng.uniform(g + u * 0.02, h)
            r = u * rng.uniform(0.0025, 0.006)
            d.ellipse((x - r, y - r * 0.55, x + r, y + r * 0.55),
                      fill=("#C9AC73", "#FFF4DC", "#D98F77")[i % 3 if i % 7 == 0 else 0])
    elif name in ("room", "classroom"):
        d.rectangle((0, g, w, h), fill="#A87B55" if name == "room" else "#8D9F8F")
        d.rectangle((0, g, w, g + u * 0.012), fill=(0, 0, 0, 40))
        if name == "room":
            d.rounded_rectangle((w * 0.07, h * 0.16, w * 0.36, h * 0.44), radius=u * 0.015, fill="#8EC9E8",
                                outline="#FFFFFF", width=int(u * 0.014))
            d.line((w * 0.215, h * 0.16, w * 0.215, h * 0.44), fill="#FFFFFF", width=int(u * 0.01))
            d.rounded_rectangle((w * 0.67, h * 0.22, w * 0.91, h * 0.36), radius=u * 0.01, fill="#F7F1E3",
                                outline="#7A5234", width=int(u * 0.012))
            draw_prop(d, "table", w * 0.82, g + u * 0.03, u * 0.28)
            draw_prop(d, "book", w * 0.82, g + u * 0.03 - u * 0.12, u * 0.09)
            d.ellipse((w * 0.2, g + u * 0.04, w * 0.8, g + u * 0.16), fill="#C75B5B")
        else:
            d.rounded_rectangle((w * 0.1, h * 0.12, w * 0.9, h * 0.44), radius=u * 0.012, fill="#2F5D4A",
                                outline="#9A6A43", width=int(u * 0.018))
            draw_prop(d, "table", w * 0.14, g + u * 0.04, u * 0.24)
    elif name in ("city", "night"):
        x = -w - scroll * 0.4  # start off-screen so panning either way stays covered
        while x < w:
            bw, bh = u * rng.uniform(0.12, 0.22), u * rng.uniform(0.2, 0.55)
            d.rectangle((x, g - bh, x + bw, g),
                        fill=rng.choice(("#56708F", "#6C86A3", "#475D7C")) if name == "city" else "#151D3D")
            for wy in range(int(g - bh + u * 0.025), int(g - u * 0.03), int(u * 0.05)):
                for wx in range(int(x + u * 0.02), int(x + bw - u * 0.03), int(u * 0.045)):
                    lit = rng.random() < (0.25 if name == "city" else 0.45)
                    d.rectangle((wx, wy, wx + u * 0.02, wy + u * 0.025), fill="#FFE39A" if lit else (20, 30, 55, 120))
            x += bw + u * 0.012
        d.rectangle((0, g, w, h), fill="#59606B" if name == "city" else "#20263F")
        for i in range(6):
            d.rectangle((i * w / 6, h * 0.91, i * w / 6 + w / 12, h * 0.918), fill=(255, 255, 255, 90))
    frame.paste(canvas)
    if name == "night":
        nature.night_sky(frame, sky_only, t)
    frame.info["sky"] = sky_only
