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

    if kind in ("cow", "goat", "dog", "cat"):
        coat = obj.get("color", {"cow": "#F4EFE6", "goat": "#CDBBA0", "dog": "#C58B4E", "cat": "#E8964A"}[kind])
        big = 1.0 if kind == "cow" else 0.82
        bx, by = 0.36 * big, 0.2 * big
        body_y = -0.38 * big
        wag = math.sin(t * (9 if kind == "dog" else 3)) * 0.08
        line([(-bx * 0.9, body_y), (-bx - 0.12, body_y - 0.12 + wag)], LINE, 0.055)
        line([(-bx * 0.9, body_y), (-bx - 0.12, body_y - 0.12 + wag)], coat, 0.032)
        legs(coat, (-bx * 0.65, -bx * 0.4, bx * 0.4, bx * 0.65), body_y, 0.055 * big)
        e(0, body_y, bx, by, coat)
        if kind == "cow":
            for cx, cy, rx in ((-0.14, body_y - 0.05, 0.09), (0.1, body_y + 0.05, 0.07)):
                e(cx, cy, rx, rx * 0.75, "#3A3236", outline=None)
        hx, hy, hr = bx + 0.02, body_y - 0.2 * big + nod, 0.17 * big
        if kind in ("cow", "goat"):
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
        muzzle = "#F2B8B0" if kind == "cow" else "#F7EBDD"
        e(hx, hy + hr * 0.45, hr * (0.75 if kind == "cow" else 0.55), hr * 0.42, muzzle)
        e(hx, hy + hr * 0.3, hr * 0.13, hr * 0.09, "#5A3A36", outline=None)
        eye(hx - hr * 0.4, hy - hr * 0.2)
        eye(hx + hr * 0.4, hy - hr * 0.2)
        if kind == "goat":
            poly([(hx - hr * 0.25, hy + hr * 0.82), (hx + hr * 0.25, hy + hr * 0.82), (hx, hy + hr * 1.4)], "#A8947A")
        if kind == "cat":
            for way in (-1, 1):
                for dy in (0.38, 0.55):
                    line([(hx + way * hr * 0.45, hy + hr * dy), (hx + way * hr * 1.35, hy + hr * (dy - 0.06))], LINE, 0.006)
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
    canvas = canvas.resize((out, out), Image.Resampling.LANCZOS)
    full = Image.new("RGBA", layer.size, (0, 0, 0, 0))
    full.paste(canvas, (round(float(obj["x"]) - out / 2), round(float(obj["y"]) - out * 0.8)))
    layer.alpha_composite(full)
