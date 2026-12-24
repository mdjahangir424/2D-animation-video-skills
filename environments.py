"""Ready-made layered backgrounds and props, sized to any frame."""
from __future__ import annotations

import math
import random
from PIL import Image, ImageDraw

NAMES = ("park", "village", "river", "room", "classroom", "city", "night")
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
        r(-0.42, -0.5, 0.42, 0.0, color or "#F3D9B1")
        p([(-0.52, -0.48), (0.0, -0.88), (0.52, -0.48)], "#B5523B")
        r(-0.09, -0.3, 0.09, 0.0, "#6E4530", 0.02)
        for wx in (-0.28, 0.28):
            r(wx - 0.09, -0.37, wx + 0.09, -0.2, "#8EC9E8", 0.015)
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
        dy = math.sin(t * 2 + x) * 0.02
        p([(-0.5, -0.16 + dy), (0.5, -0.16 + dy), (0.32, 0.02 + dy), (-0.32, 0.02 + dy)], color or "#8A5A36")
        r(-0.012, -0.72 + dy, 0.012, -0.16 + dy, "#5A3D28")
        p([(0.03, -0.7 + dy), (0.36, -0.24 + dy), (0.03, -0.24 + dy)], "#F5EFE0")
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


def draw_environment(frame, name, t):
    """Paint preset `name` over the whole frame."""
    if name not in NAMES:
        raise ValueError(f"Unsupported environment: {name}. Choose one of {', '.join(NAMES)}")
    w, h = frame.size
    u = min(w, h)
    g = h * GROUND
    rng = random.Random(name)  # deterministic so nothing flickers
    skies = {"park": ("#7CC6F2", "#DDF3FF"), "village": ("#F6B977", "#FDECC8"), "river": ("#76B7E5", "#E8F6FA"),
             "room": ("#F2DCC2", "#E8C9A8"), "classroom": ("#DDEBDD", "#C9DCCB"), "city": ("#6FA8D8", "#CFE6F5"),
             "night": ("#0B1230", "#34416F")}
    # Draw on RGB so translucent shapes blend instead of punching holes in alpha.
    canvas = _gradient(frame.size, *skies[name]).convert("RGB")
    d = ImageDraw.Draw(canvas, "RGBA")

    def hills(color, base, amp, shift):
        pts = [(i * w / 40, base + math.sin(i / 40 * math.tau * 1.3 + shift) * amp) for i in range(41)]
        d.polygon(pts + [(w, h), (0, h)], fill=color)

    def clouds():
        for i in range(3):
            cx = (rng.random() * w + t * (8 + i * 5)) % (w * 1.4) - w * 0.2
            draw_prop(d, "cloud", cx, h * (0.10 + 0.09 * i), u * (0.16 + 0.04 * i), t)

    if name in ("park", "village", "river"):
        draw_prop(d, "sun", w * 0.82, h * 0.13, u * 0.14)
        clouds()
        hills("#9CCB86", g - u * 0.13, u * 0.05, 0.6)
        hills("#7CB86C", g - u * 0.05, u * 0.03, 2.4)
    if name == "park":
        d.rectangle((0, g, w, h), fill="#69A85B")
        d.polygon([(w * 0.42, g), (w * 0.58, g), (w * 0.85, h), (w * 0.15, h)], fill="#E3CFA2")
        for x in (0.08, 0.92):
            draw_prop(d, "tree", w * x, g + u * 0.02, u * 0.36, t)
        for i in range(10):
            fx = rng.choice((rng.uniform(0, 0.18), rng.uniform(0.82, 1)))
            draw_prop(d, "flower", w * fx, rng.uniform(g + u * 0.07, h), u * 0.07,
                      color=rng.choice(("#F06BA8", "#FFFFFF", "#FF8C42")))
    elif name == "village":
        d.rectangle((0, g, w, h), fill="#C89B66")
        draw_prop(d, "house", w * 0.18, g + u * 0.01, u * 0.34)
        draw_prop(d, "house", w * 0.86, g, u * 0.26, color="#E9C39B")
        draw_prop(d, "tree", w * 0.68, g, u * 0.34, t)
    elif name == "river":
        d.rectangle((0, g - u * 0.07, w, g + u * 0.05), fill="#3F8FC4")
        for i in range(14):
            x = (rng.random() * w + t * 30) % w
            y = rng.uniform(g - u * 0.05, g + u * 0.03)
            d.line((x, y, x + u * 0.05, y), fill=(255, 255, 255, 130), width=max(2, int(u * 0.004)))
        draw_prop(d, "boat", (w * 0.2 + t * 18) % (w * 1.2), g - u * 0.01, u * 0.22, t)
        d.rectangle((0, g + u * 0.05, w, h), fill="#6FA356")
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
        x = -u * 0.02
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
