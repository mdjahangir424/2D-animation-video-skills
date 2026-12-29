"""Ready-made layered backgrounds and props, sized to any frame."""
from __future__ import annotations

import math
import random
from PIL import Image, ImageDraw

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
        r(-0.06, -0.5, 0.06, 0.0, "#7A5230", 0.03)
        for cx, cy, rr, col in ((-0.18, -0.55, 0.22, "#2F7D4F"), (0.18, -0.56, 0.23, "#2F7D4F"),
                                (0.0, -0.74, 0.27, color or "#3C9A5F")):
            e(cx + sway, cy, rr, rr, col)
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
        # A small wooden country boat: curved hull, raised gunwales, visible
        # plank seams and a restrained interior shadow. Keep the bob deterministic.
        dy = math.sin(t * 2 + x) * 0.012
        p([(-0.52, -0.19 + dy), (-0.43, -0.02 + dy), (-0.25, 0.035 + dy),
           (0.25, 0.035 + dy), (0.43, -0.02 + dy), (0.52, -0.19 + dy),
           (0.32, -0.13 + dy), (-0.32, -0.13 + dy)], "#4D3527")
        p([(-0.49, -0.18 + dy), (-0.39, -0.045 + dy), (-0.22, 0.005 + dy),
           (0.22, 0.005 + dy), (0.39, -0.045 + dy), (0.49, -0.18 + dy),
           (0.30, -0.105 + dy), (-0.30, -0.105 + dy)], color or "#A66D3F")
        # Individual plank lines follow the hull instead of reading as a flat polygon.
        for yy, inset in ((-0.145, 0.43), (-0.105, 0.34)):
            d.line([(x + a * s, y + (yy + dy) * s) for a in (-inset, -inset * 0.55, 0, inset * 0.55, inset)],
                   fill="#70472F", width=max(1, int(s * 0.018)))
        d.line([(x - 0.48 * s, y + (-0.18 + dy) * s),
                (x - 0.38 * s, y + (-0.045 + dy) * s),
                (x, y + (0.008 + dy) * s),
                (x + 0.38 * s, y + (-0.045 + dy) * s),
                (x + 0.48 * s, y + (-0.18 + dy) * s)],
               fill="#D8A875", width=max(1, int(s * 0.025)))
        # Interior benches and a dark inner well add readable construction.
        r(-0.30, -0.155 + dy, 0.30, -0.12 + dy, "#5C402E", 0.012)
        r(-0.10, -0.13 + dy, 0.10, -0.105 + dy, "#C18A55", 0.008)
        # Simple oar laid across the boat; no sail/mast in this fishing-boat pass.
        d.line([(x - 0.34 * s, y + (-0.24 + dy) * s),
                (x + 0.34 * s, y + (-0.12 + dy) * s)],
               fill="#5B3D29", width=max(1, int(s * 0.025)))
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
    canvas = _gradient(frame.size, *skies[name]).convert("RGB")
    d = ImageDraw.Draw(canvas, "RGBA")

    def at(x, depth=1.0, span=1.4):
        """Screen x of scenery at world x; nearer layers (depth 1) move fastest."""
        return (x - scroll * depth + w * (span - 1) / 2) % (w * span) - w * (span - 1) / 2

    def hills(color, base, amp, shift, depth=0.25):
        shift += scroll * depth / w * math.tau * 1.3
        pts = [(i * w / 40, base + math.sin(i / 40 * math.tau * 1.3 + shift) * amp) for i in range(41)]
        d.polygon(pts + [(w, h), (0, h)], fill=color)

    def clouds():
        for i in range(3):
            cx = (rng.random() * w + t * (8 + i * 5) - scroll * 0.1) % (w * 1.4) - w * 0.2
            draw_prop(d, "cloud", cx, h * (0.10 + 0.09 * i), u * (0.16 + 0.04 * i), t)

    def grass_tufts(y0, y1, count):
        """Deterministic foreground blades with varied height, lean and tone."""
        greens = ("#477D3D", "#568E43", "#6A9D4B", "#3F7139")
        for _ in range(count):
            gx = rng.uniform(-u * 0.02, w + u * 0.02)
            gy = rng.uniform(y0, y1)
            height = rng.uniform(u * 0.012, u * 0.038)
            lean = rng.uniform(-0.55, 0.55) * height
            tone = rng.choice(greens)
            for blade in (-1, 0, 1):
                spread = blade * height * 0.2
                d.line((gx + spread, gy, gx + spread + lean * (1 + blade * 0.2),
                        gy - height * rng.uniform(0.65, 1.0)),
                       fill=tone, width=max(1, int(u * 0.003)))

    def sky_light():
        draw_prop(d, "moon" if dark > 0.5 else "sun", w * 0.82, h * 0.13, u * 0.14)

    if name in ("park", "village", "river", "field", "market"):
        sky_light()
        clouds()
        hills("#9CCB86", g - u * 0.13, u * 0.05, 0.6, 0.15)
        hills("#7CB86C", g - u * 0.05, u * 0.03, 2.4, 0.35)
    if name == "park":
        d.rectangle((0, g, w, h), fill="#69A85B")
        px = at(w * 0.5, 1.0, 2.0)
        d.polygon([(px - w * 0.08, g), (px + w * 0.08, g), (px + w * 0.35, h), (px - w * 0.35, h)], fill="#E3CFA2")
        for x in (0.08, 0.92):
            draw_prop(d, "tree", at(w * x), g + u * 0.02, u * 0.36, t)
        for i in range(10):
            fx = rng.choice((rng.uniform(0, 0.18), rng.uniform(0.82, 1)))
            draw_prop(d, "flower", at(w * fx), rng.uniform(g + u * 0.07, h), u * 0.07,
                      color=rng.choice(("#F06BA8", "#FFFFFF", "#FF8C42")))
        grass_tufts(g + u * 0.02, h, 110)
    elif name == "village":
        d.rectangle((0, g, w, h), fill="#C89B66")
        draw_prop(d, "house", at(w * 0.18), g + u * 0.01, u * 0.34)
        draw_prop(d, "house", at(w * 0.86), g, u * 0.26, color="#E9C39B")
        draw_prop(d, "tree", at(w * 0.68), g, u * 0.34, t)
        grass_tufts(g + u * 0.015, h, 85)
    elif name == "river":
        d.rectangle((0, g - u * 0.25, w, g - u * 0.13), fill="#3F8FC4")  # far behind, also in medium shots
        # Layered current bands and broken highlights make the river read as water,
        # not a single flat blue rectangle.
        d.rectangle((0, g - u * 0.22, w, g - u * 0.19), fill="#4D9BC7")
        d.rectangle((0, g - u * 0.19, w, g - u * 0.16), fill="#5AA6D0")
        for i in range(14):
            x = (rng.random() * w + t * 30 - scroll * 0.6) % w
            y = rng.uniform(g - u * 0.23, g - u * 0.145)
            d.line((x, y, x + u * 0.05, y), fill=(255, 255, 255, 130), width=max(2, int(u * 0.004)))
        for i in range(24):
            x = (rng.random() * w + t * (12 + i % 4 * 5) - scroll * 0.55) % w
            y = rng.uniform(g - u * 0.225, g - u * 0.15)
            length = u * rng.uniform(0.012, 0.05)
            d.line((x, y, x + length * 0.45, y - u * 0.003,
                    x + length, y), fill=(220, 244, 250, rng.randint(55, 125)),
                   width=max(1, int(u * 0.0025)))
        boat_x = w * 0.72 - scroll * 0.1 + math.sin(t * 0.35) * w * 0.025
        boat_x = min(max(boat_x, u * 0.18), w - u * 0.18)
        draw_prop(d, "boat", boat_x, g - u * 0.18, u * 0.32, t)
        d.rectangle((0, g - u * 0.13, w, h), fill="#6FA356")
    elif name == "field":  # paddy field
        d.rectangle((0, g - u * 0.08, w, h), fill="#C9B85A")
        draw_prop(d, "house", at(w * 0.12, 0.5), g - u * 0.07, u * 0.16)
        draw_prop(d, "tree", at(w * 0.88, 0.5), g - u * 0.06, u * 0.26, t)
        for row in range(7):
            y = g - u * 0.05 + (h - g + u * 0.05) * (row / 6) ** 1.3
            tall = u * (0.02 + 0.006 * row)
            gap = u * (0.028 + 0.004 * row)
            for i in range(int(w / gap) + 2):
                x = (i * gap + row * 7 - scroll * (0.5 + row / 12)) % (w + gap) - gap / 2
                sway = math.sin(t * 2 + i * 0.6 + row) * tall * 0.3
                for way in (-0.5, 0, 0.5):
                    d.line((x, y, x + way * tall + sway, y - tall), fill="#6E9B3A" if row % 2 else "#86AE3F",
                           width=max(1, int(u * 0.004)))
    elif name == "market":  # village haat
        d.rectangle((0, g, w, h), fill="#C9A06C")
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
        sky_light()
        for depth, base, color, size in ((0.2, g - u * 0.12, "#6FA98A", 0.34), (0.45, g - u * 0.04, "#4F8F6B", 0.46)):
            d.rectangle((0, base, w, h), fill=color)
            for i in range(11):
                draw_prop(d, "tree", at(w * i / 8 + rng.uniform(-u, u) * 0.04, depth), base + u * 0.02,
                          u * size * rng.uniform(0.8, 1.1), t, color=color)
        d.rectangle((0, g, w, h), fill="#3F6B45")
        for x in (0.03, 0.97):
            draw_prop(d, "tree", at(w * x), g + u * 0.05, u * 0.68, t)
    elif name == "beach":
        sky_light()
        clouds()
        d.rectangle((0, g - u * 0.26, w, g - u * 0.13), fill="#2E8FC0")
        for i in range(18):
            x = (rng.random() * w + math.sin(t * 1.5 + i) * u * 0.02 - scroll * 0.3) % w
            y = rng.uniform(g - u * 0.24, g - u * 0.145)
            d.line((x, y, x + u * 0.04, y), fill=(255, 255, 255, 140), width=max(2, int(u * 0.004)))
        draw_prop(d, "boat", at(w * 0.72 + t * 8, 0.3), g - u * 0.19, u * 0.14, t)
        d.rectangle((0, g - u * 0.13, w, h), fill="#EBD39B")
        d.rectangle((0, g - u * 0.13, w, g - u * 0.118 + math.sin(t * 1.6) * u * 0.006), fill="#F4FBFD")
        for _ in range(40):
            x, y = at(rng.random() * w), rng.uniform(g + u * 0.04, h)
            d.ellipse((x, y, x + u * 0.007, y + u * 0.004), fill="#C9AC73")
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
        if name == "night":
            for _ in range(70):
                x, y, r = rng.random() * w, rng.random() * h * 0.55, rng.uniform(1, u * 0.004)
                a = int(150 + 100 * math.sin(t * 2 + x))
                d.ellipse((x - r, y - r, x + r, y + r), fill=(255, 255, 255, max(40, min(255, a))))
            draw_prop(d, "moon", w * 0.8, h * 0.14, u * 0.15)
        else:
            clouds()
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
