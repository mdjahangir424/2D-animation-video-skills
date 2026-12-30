"""Cartoon animals with simple idle and walking motion. (x, y) is the ground point."""
from __future__ import annotations

import math
from PIL import Image, ImageDraw

import nature

NAMES = ("cow", "goat", "cat", "dog", "duck", "fish", "butterfly", "hen", "rooster", "chick")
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

    def feather(x, y, angle, length, fill, outline=None):
        """A pointed, slightly rounded feather starting at (x, y)."""
        ux, uy = math.cos(angle) * length, math.sin(angle) * length
        nx, ny = -uy * 0.2, ux * 0.2
        poly([(x, y), (x + ux * 0.35 + nx, y + uy * 0.35 + ny), (x + ux * 0.8 + nx * 0.6, y + uy * 0.8 + ny * 0.6),
              (x + ux, y + uy), (x + ux * 0.8 - nx * 0.6, y + uy * 0.8 - ny * 0.6),
              (x + ux * 0.35 - nx, y + uy * 0.35 - ny)], fill, outline=outline)

    def body(points, fill, width=0.011):
        outline = nature.curve(points)
        poly(outline, fill, outline=None)
        line(outline + outline[:2], LINE, width)

    def bird_leg(x, hip, phase, color, web=False):
        swing = walk * 0.05 * phase
        lift = max(0.0, walk * phase) * 0.025
        heel = (x - 0.02 + swing * 0.35, hip * 0.5)
        foot = (x + swing, -0.014 - lift)
        line([(x, hip), heel, foot], LINE, 0.032)
        line([(x, hip), heel, foot], color, 0.019)
        toes = [(foot[0] + 0.07, -0.004 - lift), (foot[0] + 0.045, 0.004 - lift), (foot[0] - 0.035, -0.004 - lift)]
        if web:
            poly([foot, toes[0], (foot[0] + 0.04, 0.008 - lift), (foot[0] - 0.01, 0.002 - lift)], color)
        for toe in toes:
            line([foot, toe], color, 0.012)

    def duck():
        """A deshi duck: boat-shaped body, S neck, flat bill and webbed feet."""
        coat = obj.get("color", "#F6F3EA")
        base = nature.rgb(coat)
        shade, deep = nature.mix(base, (60, 48, 40), 0.2), nature.mix(base, (50, 38, 32), 0.38)
        waddle = abs(walk) * 0.012
        dip = nod + walk * 0.008
        bird_leg(-0.07, -0.14, -1, "#D97F22", web=True)
        for k, angle in enumerate((-2.55, -2.8, -3.05)):
            feather(-0.2, -0.27 - waddle, angle, 0.19 - 0.015 * k, (shade, coat, deep)[k], outline=LINE)
        body([(-0.29, -0.27 - waddle), (-0.17, -0.36 - waddle), (0.0, -0.37 - waddle), (0.1, -0.39 - waddle),
              (0.14, -0.50 + dip), (0.135, -0.57 + dip), (0.23, -0.55 + dip), (0.21, -0.45 + dip),
              (0.28, -0.32 - waddle), (0.23, -0.18 - waddle), (0.06, -0.10 - waddle), (-0.13, -0.11 - waddle),
              (-0.26, -0.19 - waddle)], coat)
        line([(-0.2, -0.15 - waddle), (-0.02, -0.12 - waddle), (0.15, -0.16 - waddle)], shade, 0.022)
        bird_leg(0.05, -0.13, 1, "#F29A38", web=True)
        flap = math.sin(t * 1.9) * 0.008
        body([(0.13, -0.31 - waddle), (0.02, -0.34 - waddle), (-0.14, -0.31 - waddle + flap),
              (-0.29, -0.24 - waddle + flap), (-0.12, -0.19 - waddle), (0.06, -0.20 - waddle)], shade, 0.008)
        for k in range(4):
            feather(0.04 - 0.055 * k, -0.245 - waddle + 0.008 * k, 3.0, 0.14, (coat, shade, deep, shade)[k],
                    outline=deep)
        for dx, dy in ((0.04, -0.295), (-0.02, -0.29), (-0.08, -0.28)):
            line([(dx, dy - waddle), (dx - 0.035, dy + 0.018 - waddle)], deep, 0.008)
        hx, hy = 0.2, -0.57 + dip
        e(hx, hy, 0.095, 0.085, coat)
        e(hx - 0.01, hy + 0.055, 0.055, 0.035, coat, outline=None)
        poly(nature.curve([(hx + 0.07, hy - 0.025), (hx + 0.16, hy - 0.002), (hx + 0.215, hy + 0.012),
                           (hx + 0.18, hy + 0.04), (hx + 0.07, hy + 0.035)]), "#F0A030")
        line([(hx + 0.08, hy + 0.017), (hx + 0.19, hy + 0.022)], "#B86E14", 0.008)
        e(hx + 0.11, hy + 0.0, 0.008, 0.005, "#8A4F10", outline=None)
        eye(hx + 0.032, hy - 0.022, 0.017)
        if not blink:
            e(hx + 0.027, hy - 0.028, 0.005, 0.005, "#FFFFFF", outline=None)

    def chicken(rooster):
        """A village hen, or a rooster with a tall comb and arched sickle tail."""
        coat = obj.get("color", "#B8461F" if rooster else "#A9713F")
        base = nature.rgb(coat)
        dark = nature.mix(base, (35, 20, 15), 0.34)
        gold = nature.mix(base, (255, 208, 110), 0.45)
        peck = 0.0 if rooster or obj.get("walk") else max(0.0, math.sin(t * 1.7)) ** 6 * 0.2
        dip = nod + walk * 0.012
        bird_leg(-0.04, -0.17, -1, "#C58A1E")
        if rooster:
            sway = math.sin(t * 2.1) * 0.008
            for k, (end, rise, color) in enumerate((((-0.50, -0.30), -0.82, "#12382F"), ((-0.55, -0.22), -0.72, "#1D5446"),
                                                    ((-0.47, -0.17), -0.64, "#173F52"), ((-0.40, -0.40), -0.76, "#0F2B33"))):
                start = (-0.14, -0.38 + 0.015 * k)
                ctrl = (-0.34 - 0.03 * k, rise + sway)
                pts = [tuple((1 - q) ** 2 * start[c] + 2 * q * (1 - q) * ctrl[c] + q * q * (end[c] + sway)
                             for c in (0, 1)) for q in (i / 12 for i in range(13))]
                upper, lower = [], []
                for i, (px, py) in enumerate(pts):  # one smooth tapering ribbon per plume
                    (ax, ay), (bx, by) = pts[max(0, i - 1)], pts[min(12, i + 1)]
                    norm = math.hypot(bx - ax, by - ay) or 1.0
                    half = 0.029 * math.sin(math.pi * (i + 1.5) / 14.5)
                    upper.append((px - (by - ay) / norm * half, py + (bx - ax) / norm * half))
                    lower.append((px + (by - ay) / norm * half, py - (bx - ax) / norm * half))
                poly(upper + lower[::-1], color, outline=None)
                line(pts[2:9], "#3F8A78", 0.008)
        else:
            for k, angle in enumerate((-2.0, -2.3, -2.6, -2.85)):
                feather(-0.15, -0.34, angle, 0.22 - 0.012 * k, (dark, coat, dark, coat)[k], outline=LINE)
        neck = [(0.06, -0.38), (0.11, -0.52 + dip + peck * 0.8), (0.19 + peck * 0.4, -0.55 + dip + peck),
                (0.21 + peck * 0.2, -0.44 + dip + peck * 0.6), (0.23, -0.32)]
        body([(-0.23, -0.36), (-0.09, -0.40), *neck, (0.20, -0.20), (0.07, -0.12), (-0.09, -0.13),
              (-0.2, -0.22)], coat)
        # Hackle feathers down the neck.
        for k in range(6):
            x = 0.09 + 0.022 * k
            feather(x + peck * 0.25, -0.46 + dip + peck * 0.5 + 0.004 * k, 1.75 + 0.05 * k, 0.11,
                    gold if k % 2 else coat)
        for x, y in ((0.14, -0.27), (0.17, -0.22), (0.10, -0.19), (-0.02, -0.17), (0.06, -0.24)):
            line([(x - 0.012, y - 0.008), (x, y + 0.008), (x + 0.012, y - 0.008)], dark, 0.008)
        bird_leg(0.06, -0.16, 1, "#E5A72E")
        wing = math.sin(t * 2.6) * 0.006
        body([(0.11, -0.33), (0.0, -0.37), (-0.14, -0.33 + wing), (-0.23, -0.24 + wing), (-0.07, -0.20),
              (0.07, -0.22)], dark if rooster else nature.mix(base, (60, 35, 20), 0.14), 0.008)
        for k in range(4):
            feather(0.03 - 0.045 * k, -0.265 + 0.004 * k, 2.85, 0.15,
                    ("#1F4F45" if rooster else dark) if k % 2 else coat, outline=LINE)
        hx, hy = 0.2 + peck * 0.45, -0.58 + dip + peck * 1.12
        tall = 1.0 if rooster else 0.55
        for dx, dy, r in ((-0.035, -0.075, 0.03), (0.005, -0.095, 0.038), (0.045, -0.078, 0.028)):
            e(hx + dx * 1.1, hy + dy * (0.6 + 0.4 * tall), r * tall, r * tall * 1.15, "#D42F2F")
        e(hx, hy, 0.078, 0.074, gold if rooster else coat)
        e(hx + 0.052, hy + 0.072, 0.022 * tall + 0.006, 0.04 * tall + 0.006, "#C92A2A")  # wattle
        poly([(hx + 0.062, hy - 0.022), (hx + 0.15, hy + 0.012), (hx + 0.064, hy + 0.02)], "#F0B43C")
        poly([(hx + 0.064, hy + 0.02), (hx + 0.128, hy + 0.026), (hx + 0.06, hy + 0.045)], "#C9891F")
        e(hx + 0.028, hy - 0.016, 0.022, 0.022, "#F3B52B", outline=None)
        eye(hx + 0.03, hy - 0.016, 0.014)

    def chick():
        coat = obj.get("color", "#F7D354")
        base = nature.rgb(coat)
        shade = nature.mix(base, (200, 130, 30), 0.35)
        hop = abs(walk) * 0.015
        bird_leg(-0.04, -0.09, -1, "#D98E22")
        bird_leg(0.05, -0.09, 1, "#E9A133")
        poly([(-0.15, -0.21 - hop), (-0.24, -0.27 - hop), (-0.14, -0.14 - hop)], coat)
        e(-0.02, -0.17 - hop, 0.16, 0.12, coat, outline=shade)
        head = -0.31 - hop + nod
        e(0.09, head, 0.105, 0.1, coat, outline=shade)
        for k in range(14):  # downy fluff
            a = k / 14 * math.tau
            line([(-0.02 + math.cos(a) * 0.15, -0.17 - hop + math.sin(a) * 0.112),
                  (-0.02 + math.cos(a) * 0.178, -0.17 - hop + math.sin(a) * 0.136)], coat, 0.012)
        body([(0.04, -0.21 - hop), (-0.11, -0.2 - hop), (-0.05, -0.11 - hop), (0.04, -0.14 - hop)], shade, 0.006)
        poly([(0.185, head - 0.012), (0.245, head + 0.012), (0.185, head + 0.032)], "#EE8A24")
        eye(0.128, head - 0.022, 0.018)
        if not blink:
            e(0.122, head - 0.028, 0.006, 0.006, "#FFFFFF", outline=None)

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
        duck()
    elif kind in ("hen", "rooster"):
        chicken(kind == "rooster")
    elif kind == "chick":
        chick()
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
