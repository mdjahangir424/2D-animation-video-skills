"""Cartoon animals with simple idle and walking motion. (x, y) is the ground point."""
from __future__ import annotations

import math
from PIL import Image, ImageDraw

NAMES = ("cow", "goat", "cat", "dog", "duck", "fish", "butterfly")
SS = 3
LINE = "#2A2630"


def draw_animal(layer, obj, t):
    kind = obj["name"]
    if kind not in NAMES:
        raise ValueError(f"Unknown animal: {kind}")
    size = float(obj.get("size", 160))
    side = math.ceil(size * 1.6 * SS)
    canvas = Image.new("RGBA", (side, side), (0, 0, 0, 0))
    d = ImageDraw.Draw(canvas)
    k, ox, oy = size * SS, side / 2, side * 0.8
    edge = max(1, round(k * 0.012))

    def box(cx, cy, rx, ry):
        return (ox + (cx - rx) * k, oy + (cy - ry) * k, ox + (cx + rx) * k, oy + (cy + ry) * k)

    def e(cx, cy, rx, ry, fill, outline=LINE):
        d.ellipse(box(cx, cy, rx, ry), fill=fill, outline=outline, width=edge)

    def poly(points, fill, outline=LINE):
        d.polygon([(ox + x * k, oy + y * k) for x, y in points], fill=fill, outline=outline)

    def line(points, fill, width):
        d.line([(ox + x * k, oy + y * k) for x, y in points], fill=fill, width=max(1, round(width * k)), joint="curve")

    walk = math.sin(t * 8) if obj.get("walk") else 0.0
    nod = math.sin(t * 2.3) * 0.012
    blink = (t + 0.7) % 3.1 < 0.12

    def eye(x, y, r=0.025):
        if blink:
            line([(x - r, y), (x + r, y)], LINE, 0.012)
        else:
            e(x, y, r, r, "#2A1E1C", outline=None)

    def legs(color, xs, top, width):
        for i, x in enumerate(xs):
            swing = walk * (0.07 if i % 2 else -0.07)
            line([(x, top), (x + swing, -0.02)], LINE, width + 0.02)
            line([(x, top), (x + swing, -0.02)], color, width)
            e(x + swing, -0.018, width * 0.75, 0.024, "#5A4640")

    def cow():
        """A village (deshi) cow: long body, shoulder hump, dewlap, broad muzzle."""
        coat = obj.get("color", "#B9784B")
        dark, pale, hoof = "#8C5432", "#EAD3B8", "#3B2E2A"

        def leg(x, phase, color):
            swing = walk * 0.06 * phase
            knee = x + swing * 0.4
            outline = [(x - 0.048, -0.33), (x + 0.048, -0.33), (knee + 0.027, -0.17), (x + swing + 0.024, -0.035),
                       (x + swing - 0.024, -0.035), (knee - 0.027, -0.17)]  # tapers to the hoof
            poly(outline, color, outline=None)
            line(outline + outline[:1], LINE, 0.012)
            poly([(x + swing - 0.034, -0.05), (x + swing + 0.034, -0.05),
                  (x + swing + 0.042, 0.0), (x + swing - 0.042, 0.0)], hoof)

        swish = math.sin(t * 1.8) * 0.035
        tail = [(-0.38, -0.51), (-0.46, -0.42), (-0.47 + swish, -0.2)]
        line(tail, LINE, 0.036)
        line(tail, coat, 0.018)
        e(-0.47 + swish, -0.16, 0.028, 0.065, hoof)
        for x, phase in ((-0.22, -1), (0.2, 1)):  # far legs, in shade
            leg(x, phase, dark)
        e(-0.1, -0.27, 0.085, 0.055, "#E6A9A0")  # udder
        for x, phase in ((-0.32, 1), (0.29, -1)):
            leg(x, phase, coat)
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

        def shape(points, fill):
            outline = curve(points)
            poly(outline, fill, outline=None)
            line(outline + outline[:2], LINE, 0.013)

        # Back, hump, neck, dewlap and belly in one silhouette.
        shape([(-0.38, -0.51), (-0.24, -0.57), (-0.04, -0.545), (0.09, -0.58), (0.2, -0.665), (0.3, -0.62),
               (0.42, -0.65 + nod), (0.52, -0.59 + nod), (0.5, -0.47 + nod), (0.42, -0.38), (0.39, -0.29),
               (0.3, -0.29), (0.14, -0.29), (-0.08, -0.27), (-0.26, -0.29), (-0.39, -0.37), (-0.42, -0.45)], coat)
        line([(0.47, -0.45 + nod), (0.39, -0.37), (0.365, -0.31)], pale, 0.028)  # dewlap fold
        line([(-0.29, -0.47), (-0.31, -0.38), (-0.26, -0.33)], dark, 0.012)  # hip
        line([(0.22, -0.52), (0.19, -0.43), (0.23, -0.35)], dark, 0.012)  # shoulder

        hx, hy = 0.5, -0.64 + nod
        flick = math.sin(t * 3.7) * 0.01
        for way in (-1, 1):
            horn = [(hx + way * 0.05, hy - 0.1), (hx + way * 0.11, hy - 0.14), (hx + way * 0.125, hy - 0.185),
                    (hx + way * 0.105, hy - 0.215)]
            line(horn, LINE, 0.034)
            line(horn, "#EFE3C4", 0.017)
            shape([(hx + way * 0.075, hy - 0.065), (hx + way * 0.14, hy - 0.095 + flick),
                   (hx + way * 0.205, hy - 0.06 + flick), (hx + way * 0.14, hy - 0.022 + flick),
                   (hx + way * 0.075, hy - 0.02)], coat)
            line([(hx + way * 0.105, hy - 0.052), (hx + way * 0.17, hy - 0.06 + flick)], "#E6A9A0", 0.018)
        shape([(hx - 0.095, hy - 0.085), (hx - 0.045, hy - 0.125), (hx + 0.045, hy - 0.125), (hx + 0.095, hy - 0.085),
               (hx + 0.078, hy + 0.02), (hx + 0.07, hy + 0.1), (hx - 0.07, hy + 0.1), (hx - 0.078, hy + 0.02)], coat)
        e(hx, hy + 0.11, 0.096, 0.066, pale)
        for way in (-1, 1):
            e(hx + way * 0.04, hy + 0.098, 0.015, 0.021, "#5A3A36", outline=None)
            eye(hx + way * 0.055, hy - 0.035, 0.019)
            if not blink:
                e(hx + way * 0.055 - 0.006, hy - 0.042, 0.006, 0.006, "#FFFFFF", outline=None)
        line([(hx - 0.035, hy + 0.147), (hx, hy + 0.155), (hx + 0.035, hy + 0.147)], "#5A3A36", 0.009)

    if kind == "cow":
        cow()
    elif kind in ("goat", "dog", "cat"):
        coat = obj.get("color", {"goat": "#CDBBA0", "dog": "#C58B4E", "cat": "#E8964A"}[kind])
        big = 0.82
        bx, by = 0.36 * big, 0.2 * big
        body_y = -0.38 * big
        wag = math.sin(t * (9 if kind == "dog" else 3)) * 0.08
        if kind == "cat":
            tail = [(-bx * 0.9, body_y), (-bx - 0.08, body_y - 0.16),
                    (-bx - 0.07 + wag * 0.25, body_y - 0.34),
                    (-bx + 0.015 + wag * 0.35, body_y - 0.43)]
        elif kind == "goat":
            tail = [(-bx * 0.9, body_y), (-bx - 0.08, body_y - 0.04),
                    (-bx - 0.11, body_y + 0.035)]
        else:
            tail = [(-bx * 0.9, body_y), (-bx - 0.08, body_y - 0.08 + wag * 0.35),
                    (-bx - 0.15, body_y - 0.17 + wag)]
        line(tail, LINE, 0.055)
        line(tail, coat, 0.032)
        legs(coat, (-bx * 0.65, -bx * 0.4, bx * 0.4, bx * 0.65), body_y, 0.055 * big)
        e(0, body_y, bx, by, coat)
        # Shoulder/chest mass and a subtle belly plane give the torso more anatomy.
        e(bx * 0.52, body_y - 0.035, bx * 0.36, by * 0.78, coat)
        hx, hy, hr = bx + 0.02, body_y - 0.2 * big + nod, 0.17 * big
        if kind == "goat":
            for way in (-1, 1):
                poly([(hx + way * hr * 0.35, hy - hr * 0.8), (hx + way * hr * 0.9, hy - hr * 1.55),
                      (hx + way * hr * 0.75, hy - hr * 0.6)], "#E9DCC0")
                e(hx + way * hr * 1.05, hy - hr * 0.25, hr * 0.42, hr * 0.22, coat)
        elif kind == "cat":
            for way in (-1, 1):
                poly([(hx + way * hr * 0.9, hy - hr * 0.3), (hx + way * hr * 0.75, hy - hr * 1.35),
                      (hx + way * hr * 0.15, hy - hr * 0.9)], coat)
        e(hx, hy, hr, hr, coat)
        if kind == "dog":
            for way in (-1, 1):
                e(hx + way * hr * 0.9, hy + hr * 0.05, hr * 0.3, hr * 0.65, "#8A5A32")
        if kind == "dog":
            # Forward muzzle and dark nose establish a canine profile.
            e(hx + hr * 0.48, hy + hr * 0.43, hr * 0.48, hr * 0.27, "#F0D9BF")
            poly([(hx + hr * 0.78, hy + hr * 0.31), (hx + hr * 0.98, hy + hr * 0.38),
                  (hx + hr * 0.8, hy + hr * 0.49)], "#352B2A")
            e(hx - hr * 0.12, hy + hr * 0.48, hr * 0.42, hr * 0.32, "#F0D9BF")
        elif kind == "cat":
            # Short feline muzzle, split nose and whisker pads.
            e(hx + hr * 0.1, hy + hr * 0.43, hr * 0.32, hr * 0.22, "#F5E7D8")
            poly([(hx + hr * 0.05, hy + hr * 0.35), (hx + hr * 0.2, hy + hr * 0.35),
                  (hx + hr * 0.125, hy + hr * 0.45)], "#B96D78")
            for way in (-1, 1):
                for dy in (0.38, 0.55):
                    line([(hx + way * hr * 0.25, hy + hr * dy),
                          (hx + way * hr * 1.05, hy + hr * (dy - 0.05))], "#E9D9C8", 0.009)
        else:
            # Goat has a narrow muzzle, horns and a short beard.
            e(hx + hr * 0.28, hy + hr * 0.48, hr * 0.35, hr * 0.2, "#E9DCC0")
            poly([(hx + hr * 0.12, hy - hr * 0.88), (hx + hr * 0.18, hy - hr * 1.48),
                  (hx + hr * 0.38, hy - hr * 0.92)], "#E9DCC0")
            poly([(hx - hr * 0.08, hy + hr * 0.68), (hx + hr * 0.34, hy + hr * 0.68),
                  (hx + hr * 0.2, hy + hr * 1.35)], "#A8947A")
        e(hx + hr * 0.05, hy + hr * 0.3, hr * 0.11, hr * 0.08, "#5A3A36", outline=None)
        eye(hx - hr * 0.4, hy - hr * 0.2)
        eye(hx + hr * 0.4, hy - hr * 0.2)
    elif kind == "duck":
        coat = obj.get("color", "#FFFFFF")
        legs("#F29A38", (-0.05, 0.06), -0.14, 0.03)
        e(-0.03, -0.25, 0.25, 0.16, coat)
        poly([(-0.24, -0.3), (-0.38, -0.42), (-0.2, -0.2)], coat)
        e(-0.05, -0.26, 0.13, 0.08, "#E8E4DA")
        e(0.17, -0.45 + nod, 0.12, 0.12, coat)
        poly([(0.27, -0.46 + nod), (0.42, -0.42 + nod), (0.27, -0.39 + nod)], "#F29A38")
        eye(0.2, -0.48 + nod, 0.018)
    elif kind == "fish":
        coat = obj.get("color", "#F28C3B")
        flap, bob = math.sin(t * 7) * 0.07, math.sin(t * 2) * 0.03
        poly([(-0.22, -0.3 + bob), (-0.45, -0.44 + bob + flap), (-0.45, -0.16 + bob + flap)], coat)
        e(0.02, -0.3 + bob, 0.29, 0.17, coat)
        poly([(-0.08, -0.45 + bob), (0.08, -0.56 + bob), (0.14, -0.45 + bob)], coat)
        e(0.18, -0.34 + bob, 0.05, 0.05, "#FFFFFF")
        eye(0.195, -0.34 + bob)
    else:  # butterfly
        coat = obj.get("color", "#9B6BE0")
        open_ = 0.35 + 0.65 * abs(math.sin(t * 9))
        y = -0.35 + math.sin(t * 3) * 0.08
        for way in (-1, 1):
            e(way * 0.17 * open_, y - 0.08, 0.17 * open_, 0.14, coat)
            e(way * 0.13 * open_, y + 0.1, 0.12 * open_, 0.1, "#F6A6D0")
        e(0, y, 0.03, 0.17, "#3A2E3F")
        for way in (-1, 1):
            line([(0, y - 0.15), (way * 0.09, y - 0.28)], LINE, 0.01)

    if int(obj.get("facing", 1)) < 0:
        canvas = canvas.transpose(Image.Transpose.FLIP_LEFT_RIGHT)
    out = side // SS
    canvas = canvas.resize((out, out), Image.Resampling.BOX)
    full = Image.new("RGBA", layer.size, (0, 0, 0, 0))
    full.paste(canvas, (round(float(obj["x"]) - out / 2), round(float(obj["y"]) - out * 0.8)))
    layer.alpha_composite(full)
