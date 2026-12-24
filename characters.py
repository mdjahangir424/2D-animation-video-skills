"""Stylised 2D characters. Drawn supersampled so edges stay smooth."""
from __future__ import annotations

import math
from PIL import Image, ImageDraw

from lip_sync import viseme_geometry

SS = 3  # supersampling factor

PRESETS = {
    "boy":     {"shirt": "#2F80ED", "pants": "#2D3A55", "hair": "#1F1A22", "hair_style": "short", "head": 0.205},
    "girl":    {"shirt": "#E85D9A", "pants": "#5B3A70", "hair": "#2A1B18", "hair_style": "ponytail", "head": 0.205},
    "man":     {"shirt": "#2E7D6B", "pants": "#263238", "hair": "#201A18", "hair_style": "side", "head": 0.17},
    "woman":   {"shirt": "#C0392B", "pants": "#6D2E46", "hair": "#1C1416", "hair_style": "long", "head": 0.17},
    "elder":   {"shirt": "#F2EDE4", "pants": "#6B705C", "hair": "#D9D9D9", "hair_style": "side", "head": 0.175,
                "beard": "#E6E6E6", "glasses": True},
    "teacher": {"shirt": "#6C4AB6", "pants": "#2B2D42", "hair": "#241C1C", "hair_style": "bun", "head": 0.175,
                "glasses": True},
}

# Hand and elbow targets in units of character size, relative to the shoulder.
# x is mirrored per side (positive = away from the body); y grows downward.
_DOWN = ((0.075, 0.15), (0.095, 0.29))
POSES = {
    "swing":         (_DOWN, _DOWN),
    "idle":          (_DOWN, _DOWN),
    "wave":          (_DOWN, ((0.14, -0.02), (0.15, -0.19))),
    "hands_on_hips": (((0.13, 0.13), (0.02, 0.25)), ((0.13, 0.13), (0.02, 0.25))),
    "point":         (_DOWN, ((0.15, 0.01), (0.31, -0.03))),
    "think":         (((0.05, 0.16), (-0.07, 0.17)), ((0.09, 0.12), (-0.075, -0.02))),
    "cheer":         (((0.11, -0.08), (0.15, -0.24)), ((0.11, -0.08), (0.15, -0.24))),
    "shrug":         (((0.11, 0.12), (0.21, 0.04)), ((0.11, 0.12), (0.21, 0.04))),
    "explain":       (((0.08, 0.15), (0.09, 0.14)), ((0.13, 0.11), (0.23, 0.08))),
    "clap":          (((0.09, 0.12), (-0.085, 0.09)), ((0.09, 0.12), (-0.085, 0.09))),
}
EXPRESSIONS = ("smile", "happy", "neutral", "sad", "angry", "surprised")


def _smooth(p):
    p = max(0.0, min(1.0, p))
    return p * p * (3 - 2 * p)


def state_at(obj, t):
    """Apply the `actions` timeline; arm poses blend over `blend` seconds."""
    pose = obj.get("arm_pose", "swing")
    expression = obj.get("expression", "smile")
    previous, since, blend = pose, None, 0.3
    for action in sorted(obj.get("actions", []), key=lambda a: float(a.get("at", 0))):
        at = float(action.get("at", 0))
        if t < at:
            break
        if "arm_pose" in action:
            previous, pose = pose, action["arm_pose"]
            since, blend = at, float(action.get("blend", 0.3))
        expression = action.get("expression", expression)
    mix = 1.0 if since is None or blend <= 0 else _smooth((t - since) / blend)
    return previous, pose, mix, expression


def _arm_points(pose, side_index, side, t):
    elbow, hand = POSES.get(pose, POSES["swing"])[side_index]
    ex, ey, hx, hy = elbow[0] * side, elbow[1], hand[0] * side, hand[1]
    if pose == "wave" and side_index == 1:
        hx += math.sin(t * 9) * 0.045 * side
    elif pose == "clap":
        hx += (0.5 + 0.5 * math.sin(t * 14)) * 0.05 * side
    elif pose == "cheer":
        hy += math.sin(t * 10) * 0.02
    elif pose == "explain":
        hy += math.sin(t * 4 + side_index) * 0.025
    return ex, ey, hx, hy


class _Pen:
    """Draws in character units: (0, 0) is between the feet, y up is negative."""

    def __init__(self, draw, ox, oy, scale):
        self.d, self.ox, self.oy, self.k = draw, ox, oy, scale

    def p(self, x, y):
        return (self.ox + x * self.k, self.oy + y * self.k)

    def box(self, x0, y0, x1, y1):
        return (*self.p(x0, y0), *self.p(x1, y1))

    def w(self, width):
        return max(1, round(width * self.k))

    def ellipse(self, cx, cy, rx, ry, fill=None, outline=None, width=0.008):
        self.d.ellipse(self.box(cx - rx, cy - ry, cx + rx, cy + ry), fill=fill,
                       outline=outline, width=self.w(width))

    def line(self, pts, fill, width, round_ends=True):
        xy = [self.p(*q) for q in pts]
        self.d.line(xy, fill=fill, width=self.w(width), joint="curve")
        if round_ends:
            r = self.w(width) / 2
            for x, y in xy:
                self.d.ellipse((x - r, y - r, x + r, y + r), fill=fill)

    def limb(self, pts, fill, width, outline):
        self.line(pts, outline, width + 0.016)
        self.line(pts, fill, width)


def draw_person(layer, obj, t):
    """Composite one character onto `layer`. obj x/y is the feet position."""
    look_cfg = {**PRESETS.get(obj.get("preset", "boy"), PRESETS["boy"]), **obj}
    size = float(obj.get("size", 180))
    half_w, top, bottom = 0.6, 1.2, 0.08
    canvas = Image.new("RGBA", (math.ceil(size * half_w * 2 * SS), math.ceil(size * (top + bottom) * SS)), (0, 0, 0, 0))
    pen = _Pen(ImageDraw.Draw(canvas), size * half_w * SS, size * top * SS, size * SS)
    _draw(pen, look_cfg, t)
    if int(obj.get("facing", 1)) < 0:
        canvas = canvas.transpose(Image.Transpose.FLIP_LEFT_RIGHT)
    out_w, out_h = canvas.width // SS, canvas.height // SS
    canvas = canvas.resize((out_w, out_h), Image.Resampling.LANCZOS)
    full = Image.new("RGBA", layer.size, (0, 0, 0, 0))
    full.paste(canvas, (round(float(obj["x"]) - size * half_w), round(float(obj["y"]) - size * top)))
    layer.alpha_composite(full)


def _draw(pen, o, t):
    line = o.get("outline", "#2A2630")
    skin = o.get("skin", "#F1C29B")
    shirt = o.get("shirt", o.get("color", "#2563EB"))
    pants, hair = o["pants"], o["hair"]
    shoe = o.get("shoes", "#2B2522")
    hr = float(o["head"])
    style = o["hair_style"]
    previous, pose, mix, expression = state_at(o, t)

    walking = bool(o.get("walk"))
    phase = t * float(o.get("walk_speed", 8))
    gait = math.sin(phase) if walking else 0.0
    bob = -abs(math.cos(phase)) * 0.018 if walking else math.sin(t * 2.2) * 0.004
    hip_y, shoulder_y = -0.36 + bob, -0.62 + bob
    head_cy = -0.66 - hr + bob

    pen.ellipse(0, 0, 0.22, 0.028, fill=(20, 30, 40, 60))
    # Legs: the swinging foot lifts off the ground.
    for side in (-1, 1):
        swing = gait * side
        lift = max(0.0, math.cos(phase) * side) * 0.05 if walking else 0.0
        foot = (side * 0.065 + swing * 0.11, -0.035 - lift)
        knee = (side * 0.062 + swing * 0.055 + (0.02 if walking else 0), -0.19 - lift * 0.5)
        pen.limb([(side * 0.055, hip_y), knee, foot], pants, 0.068, line)
        pen.ellipse(foot[0] + 0.022, foot[1] + 0.012, 0.062, 0.03, fill=shoe, outline=line)

    # Hair behind the head.
    if style == "long":
        pen.d.rounded_rectangle(pen.box(-hr * 1.12, head_cy - hr * 0.4, hr * 1.12, head_cy + hr * 1.55),
                                radius=pen.w(hr * 0.7), fill=hair)
    elif style == "ponytail":
        sway = math.sin(t * 3 + phase * 0.2) * 0.012
        pen.ellipse(-hr * 1.15 + sway, head_cy + hr * 0.25, hr * 0.38, hr * 0.72, fill=hair)
    elif style == "bun":
        pen.ellipse(0, head_cy - hr * 1.05, hr * 0.45, hr * 0.4, fill=hair, outline=line)

    # Torso.
    pen.d.rounded_rectangle(pen.box(-0.125, shoulder_y - 0.02, 0.125, hip_y + 0.035),
                            radius=pen.w(0.06), fill=shirt, outline=line, width=pen.w(0.009))
    pen.d.rounded_rectangle(pen.box(-0.038, shoulder_y - 0.075, 0.038, shoulder_y),
                            radius=pen.w(0.02), fill=skin)
    pen.d.polygon([pen.p(-0.05, shoulder_y - 0.02), pen.p(0, shoulder_y + 0.045), pen.p(0.05, shoulder_y - 0.02)], fill=skin)

    # Head, ears.
    for side in (-1, 1):
        pen.ellipse(side * hr * 0.98, head_cy + hr * 0.08, hr * 0.17, hr * 0.22, fill=skin, outline=line)
    pen.ellipse(0, head_cy, hr, hr, fill=skin, outline=line, width=0.009)
    _hair_front(pen, style, hair, hr, head_cy)
    _face(pen, o, t, expression, hr, head_cy, line, hair)

    # Arms go last so gestures can pass in front of the face.
    for index, side in enumerate((-1, 1)):
        a = _arm_points(previous, index, side, t)
        b = _arm_points(pose, index, side, t)
        ex, ey, hx, hy = (a[i] + (b[i] - a[i]) * mix for i in range(4))
        if walking and pose == "swing":
            ex -= gait * side * 0.035
            hx -= gait * side * 0.08
        sx, sy = side * 0.108, shoulder_y + 0.03
        elbow, hand = (sx + ex, sy + ey), (sx + hx, sy + hy)
        pen.limb([(sx, sy), elbow, hand], skin, 0.046, line)
        pen.limb([(sx, sy), ((sx + elbow[0]) / 2, (sy + elbow[1]) / 2)], shirt, 0.058, line)
        pen.ellipse(hand[0], hand[1], 0.036, 0.036, fill=skin, outline=line)
        if pose == "point" and side == 1 and mix > 0.5:
            pen.limb([hand, (hand[0] + 0.07, hand[1] - 0.008)], skin, 0.02, line)


def _hair_front(pen, style, hair, hr, cy):
    """The hairline stays above the brows so the eyes are never covered."""
    def poly(points):
        pen.d.polygon([pen.p(x * hr, cy + y * hr) for x, y in points], fill=hair)

    # Cap following the skull from temple to temple, closed along the hairline.
    arc = [(1.04 * math.cos(math.radians(a)), 1.06 * math.sin(math.radians(a))) for a in range(185, 356, 10)]
    if style == "short":
        front = [(0.9, -0.45), (0.55, -0.6), (0.3, -0.5), (0.0, -0.68), (-0.35, -0.55), (-0.9, -0.42)]
    elif style == "side":
        front = [(0.92, -0.4), (0.65, -0.68), (-0.3, -0.62), (-0.92, -0.38)]
    elif style == "ponytail":
        front = [(0.92, -0.35), (0.6, -0.55), (0.1, -0.62), (-0.5, -0.45), (-0.92, -0.3)]
    else:
        front = [(0.92, -0.3), (0.55, -0.62), (0.0, -0.72), (-0.55, -0.62), (-0.92, -0.3)]
    poly(arc + front)


def _face(pen, o, t, expression, hr, cy, line, hair):
    period = float(o.get("blink_period", 3.7))
    blink = abs((t + float(o.get("blink_offset", 0.4))) % period - 0.12) < 0.07
    size = float(o.get("size", 180))
    look = max(-0.07, min(0.07, float(o.get("look", 0)) / max(1.0, size * 0.19)))
    eye_y = cy - hr * 0.02
    for side in (-1, 1):
        ex = side * hr * 0.4
        if blink or (expression == "happy"):
            pen.d.arc(pen.box(ex - hr * 0.17, eye_y - hr * 0.1, ex + hr * 0.17, eye_y + hr * 0.14),
                      200, 340, fill=line, width=pen.w(hr * 0.07))
        else:
            big = 1.18 if expression == "surprised" else 1.0
            pen.ellipse(ex, eye_y, hr * 0.17 * big, hr * 0.2 * big, fill="#FFFFFF", outline=line, width=0.005)
            px = ex + look * hr * 1.4
            pen.ellipse(px, eye_y + hr * 0.03, hr * 0.095, hr * 0.11, fill="#2A1E1C")
            pen.ellipse(px - hr * 0.03, eye_y - hr * 0.01, hr * 0.03, hr * 0.03, fill="#FFFFFF")
        inner, outer = -0.37, -0.34
        if expression == "angry":
            inner, outer = -0.22, -0.40
        elif expression == "sad":
            inner, outer = -0.40, -0.28
        elif expression == "surprised":
            inner, outer = -0.42, -0.42
        pen.line([(side * hr * 0.24, cy + hr * inner), (side * hr * 0.57, cy + hr * outer)], hair, hr * 0.075)
        pen.ellipse(side * hr * 0.64, cy + hr * 0.3, hr * 0.15, hr * 0.075, fill=(236, 128, 118, 95))
    pen.line([(hr * 0.02, cy + hr * 0.13), (hr * 0.08, cy + hr * 0.27), (hr * 0.0, cy + hr * 0.29)],
             "#B97D68", hr * 0.045)
    if o.get("beard"):
        pen.d.chord(pen.box(-hr * 0.78, cy - hr * 0.1, hr * 0.78, cy + hr * 1.18), 25, 155, fill=o["beard"])
    _mouth(pen, o, t, expression, hr, cy + hr * 0.56, line)
    if o.get("glasses"):
        for side in (-1, 1):
            pen.ellipse(side * hr * 0.4, eye_y, hr * 0.26, hr * 0.25, outline="#3A3A44", width=hr * 0.05)
        pen.line([(-hr * 0.14, eye_y), (hr * 0.14, eye_y)], "#3A3A44", hr * 0.05)


def _mouth(pen, o, t, expression, hr, my, line):
    def oval(half_w, half_h, tongue=True):
        pen.ellipse(0, my, half_w, half_h, fill="#7E2036", outline=line, width=0.006)
        if tongue and half_h > hr * 0.08:
            pen.ellipse(0, my + half_h * 0.5, half_w * 0.6, half_h * 0.35, fill="#E8828C")

    def stroke(half_w, dy=0.0):
        pen.line([(-half_w, my + dy), (half_w, my + dy)], "#7A263A", hr * 0.07)

    viseme = o.get("_viseme_state")
    if viseme:
        g = viseme_geometry(viseme.get("viseme", "REST"), float(viseme.get("opening", 0.0)))
        w, h, shape = hr * g["width"] * 1.15, max(hr * 0.012, hr * g["height"]), g["shape"]
        if shape in ("closed", "line"):
            stroke(w)
        elif shape == "lip_bite":
            stroke(w, hr * 0.04)
            pen.d.rectangle(pen.box(-w * 0.6, my - hr * 0.035, w * 0.6, my + hr * 0.015), fill="#FFF4E6")
        elif shape == "teeth":
            pen.d.rounded_rectangle(pen.box(-w, my - h * 1.6, w, my + h * 1.6), radius=pen.w(h), fill="#FFF4E6",
                                    outline=line, width=pen.w(0.006))
            stroke(w * 0.85)
        else:
            oval(w, h)
            if shape in ("wide", "tongue"):
                pen.d.rectangle(pen.box(-w * 0.55, my - h * 0.8, w * 0.55, my - h * 0.35), fill="#FFF4E6")
        return

    level = float(o.get("_audio_level", 0.0)) if o.get("lip_sync") else 0.0
    intervals = o.get("speaking", [])
    speaking = any(a <= t <= b for a, b in intervals)
    # With several characters, `speaking` intervals decide whose turn the audio is.
    if level > 0.06 and (speaking or not intervals):
        level = min(1.0, level)
        oval(hr * (0.17 + 0.06 * math.sin(t * 11)), hr * (0.04 + 0.2 * level))
    elif speaking and not o.get("lip_sync"):
        openness = abs(math.sin(t * 13)) * 0.7 + abs(math.sin(t * 7.3)) * 0.3
        oval(hr * 0.18, hr * (0.025 + 0.16 * openness))
    elif expression == "surprised":
        oval(hr * 0.12, hr * 0.17, tongue=False)
    elif expression == "happy":
        pen.d.chord(pen.box(-hr * 0.3, my - hr * 0.22, hr * 0.3, my + hr * 0.2), 0, 180, fill="#7E2036",
                    outline=line, width=pen.w(0.006))
    elif expression in ("sad", "angry"):
        pen.d.arc(pen.box(-hr * 0.22, my - hr * 0.02, hr * 0.22, my + hr * 0.28), 200, 340,
                  fill="#7A263A", width=pen.w(hr * 0.07))
    elif expression == "neutral":
        stroke(hr * 0.15)
    else:
        pen.d.arc(pen.box(-hr * 0.25, my - hr * 0.22, hr * 0.25, my + hr * 0.1), 20, 160,
                  fill="#7A263A", width=pen.w(hr * 0.07))
