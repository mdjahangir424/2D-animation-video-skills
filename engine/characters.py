"""Stylised 2D characters. Drawn supersampled so edges stay smooth."""
from __future__ import annotations

import math
from PIL import Image, ImageColor, ImageDraw

from lip_sync import viseme_geometry
from performance import resolve_profile
from facial_performance import resolve_facial_state
from body_mechanics import resolve_body_mechanics
import anatomy
import cast
import gait as gaitlib
from arm_motion import arm_joints
from anatomy import SIT_DROP

SS = 3  # supersampling factor

PRESETS = {
    "boy":     {"shirt": "#2F80ED", "pants": "#2D3A55", "hair": "#1F1A22", "hair_style": "short", "head": 0.14},
    "girl":    {"shirt": "#E85D9A", "pants": "#5B3A70", "hair": "#2A1B18", "hair_style": "ponytail", "head": 0.14},
    "man":     {"shirt": "#2E7D6B", "pants": "#263238", "hair": "#201A18", "hair_style": "side", "head": 0.115},
    "woman":   {"shirt": "#C0392B", "pants": "#6D2E46", "hair": "#1C1416", "hair_style": "long", "head": 0.115},
    "elder":   {"shirt": "#F2EDE4", "pants": "#6B705C", "hair": "#D9D9D9", "hair_style": "side", "head": 0.117,
                "beard": "#E6E6E6", "glasses": True},
    "teacher": {"shirt": "#6C4AB6", "pants": "#2B2D42", "hair": "#241C1C", "hair_style": "bun", "head": 0.117,
                "glasses": True},
    "farmer":    {"shirt": "#E9E4D4", "pants": "#4A5A3C", "hair": "#1F1A18", "hair_style": "short", "head": 0.115,
                  "skin": "#C98F66", "lungi": "#2F6B4F", "gamcha": "#C8402F", "hat": "mathal", "barefoot": True},
    "fisherman": {"shirt": "#4F7C8A", "pants": "#3B4A57", "hair": "#2A2422", "hair_style": "short", "head": 0.115,
                  "skin": "#B9805A", "lungi": "#3D5A8C", "gamcha": "#E0A030", "headband": True,
                  "beard": "#2E2725", "barefoot": True},
    "bou":       {"shirt": "#D9486A", "pants": "#B83255", "hair": "#1C1416", "hair_style": "bun", "head": 0.115,
                  "skin": "#E3AC82", "saree": "#E8A13A", "border": "#B8243C", "ghomta": True,
                  "bangles": "#C0243C", "barefoot": True},
    "dadi":      {"shirt": "#8A9BA8", "pants": "#ECE8DE", "hair": "#CFCBC6", "hair_style": "bun", "head": 0.117,
                  "skin": "#D9A67E", "saree": "#F4F1E8", "border": "#3F6E66", "ghomta": True,
                  "glasses": True, "barefoot": True},
    "rakhal":    {"shirt": "#D98A2B", "pants": "#4D4A45", "hair": "#241A16", "hair_style": "short", "head": 0.14,
                  "skin": "#C98F66", "lungi": "#7A3E48", "gamcha": "#3F8F5B", "barefoot": True},
    "kishori":   {"shirt": "#2FA39A", "pants": "#35507A", "hair": "#1E1614", "hair_style": "braids", "head": 0.14,
                  "skin": "#E0A87E", "ribbon": "#D8343F", "barefoot": True},
}
PRESETS["elder"]["old"] = PRESETS["dadi"]["old"] = True
PRESETS.update(cast.LOOKS)

# Hand and elbow targets in units of character size, relative to the shoulder.
# x is mirrored per side (positive = away from the body); y grows downward.
_DOWN = ((0.045, 0.155), (0.052, 0.305))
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
VIEWS = ("front", "side")
GAITS = ("walk", "run")
HOLDABLE = ("book", "ball", "flower", "cup", "phone", "bag")
TURN = 0.12  # seconds each half of a turn takes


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


def acting_at(obj, t):
    """Body state from the `actions` timeline: view, facing, gait, sit, jump, hold."""
    act = {"view": obj.get("view", "front"), "facing": int(obj.get("facing", 1)),
           "gait": obj.get("gait", "walk"), "walk": bool(obj.get("walk")),
           "hold": obj.get("hold"), "sit": 1.0 if obj.get("sit") else 0.0,
           "jump": 0.0, "turn": 1.0, "look": float(obj.get("look", 0.0)),
           "blink": 0.0, "head_nod": 0.0}
    for action in sorted(obj.get("actions", []), key=lambda a: float(a.get("at", 0))):
        at = float(action.get("at", 0))
        if "view" in action or "facing" in action:
            # Narrow the body around the switch so it reads as a turn.
            act["turn"] = min(act["turn"], 0.2 + 0.8 * min(1.0, abs(t - at) / TURN))
        if t < at:
            continue
        for key in ("view", "facing", "gait", "walk", "hold"):
            if key in action:
                act[key] = action[key]
        if "sit" in action:
            goal = 1.0 if action["sit"] else 0.0
            act["sit"] += (goal - act["sit"]) * _smooth((t - at) / float(action.get("blend", 0.4)))
        if "look" in action:
            blend = max(0.0, float(action.get("blend", 0.25)))
            progress = 1.0 if blend == 0 else _smooth((t - at) / blend)
            previous_look = float(action.get("_previous_look", act["look"]))
            act["look"] = previous_look + (float(action["look"]) - previous_look) * progress
        if "blink" in action and action["blink"]:
            duration = max(0.06, float(action.get("duration", 0.16)))
            p = (t - at) / duration
            if 0.0 <= p <= 1.0:
                act["blink"] = max(act["blink"], math.sin(math.pi * p) ** 0.7)
        if "head_nod" in action:
            duration = max(0.06, float(action.get("duration", 0.45)))
            p = (t - at) / duration
            if 0.0 <= p <= 1.0:
                act["head_nod"] = float(action["head_nod"]) * math.sin(math.pi * p)
        if "jump" in action:
            p = (t - at) / float(action.get("duration", 0.6))
            if 0 < p < 1:
                act["jump"] = float(action["jump"]) * 4 * p * (1 - p)
    return act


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

    img = None  # backing image, needed to tilt the head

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

    def blob(self, pts, fill, outline=None, width=0.006, smooth=True):
        """Filled organic shape; `smooth` runs a closed spline through pts."""
        if smooth:
            pts = _spline(pts)
        xy = [self.p(*q) for q in pts]
        self.d.polygon(xy, fill=fill)
        if outline:
            self.d.line(xy + xy[:2], fill=outline, width=self.w(width), joint="curve")

    def stroke(self, pts, fill, width):
        """Open smooth curve, used for creases, lashes and hair strands."""
        full = [pts[0], *pts, pts[-1]]
        out = []
        for i in range(len(full) - 3):
            out += [_catmull(*full[i:i + 4], n / 8) for n in range(8)]
        out.append(pts[-1])
        self.line(out, fill, width, round_ends=False)

    def chain(self, pts, widths, fill, outline, edge=0.007):
        """Jointed limb drawn as one silhouette (outline pass, then fill pass)."""
        for grow, colour in ((edge * 2, outline), (0.0, fill)):
            for start, end, a, b in zip(pts, pts[1:], widths, widths[1:]):
                a, b = a + grow, b + grow
                dx, dy = end[0] - start[0], end[1] - start[1]
                length = math.hypot(dx, dy) or 1.0
                nx, ny = -dy / length / 2, dx / length / 2
                self.d.polygon([self.p(start[0] + nx * a, start[1] + ny * a),
                                self.p(end[0] + nx * b, end[1] + ny * b),
                                self.p(end[0] - nx * b, end[1] - ny * b),
                                self.p(start[0] - nx * a, start[1] - ny * a)], fill=colour)
                self.ellipse(*start, a / 2, a / 2, fill=colour)
                self.ellipse(*end, b / 2, b / 2, fill=colour)

    def limb(self, pts, fill, width, outline):
        self.line(pts, outline, width + 0.016)
        self.line(pts, fill, width)

    def tapered_limb(self, pts, fill, outline, widths, joint_radius=0.0):
        """Draw a three-point limb with tapered segments and a readable joint."""
        for start, end, start_width, end_width in zip(pts, pts[1:], widths, widths[1:]):
            dx, dy = end[0] - start[0], end[1] - start[1]
            length = math.hypot(dx, dy) or 1.0
            nx, ny = -dy / length, dx / length
            polygon = [
                (start[0] + nx * start_width / 2, start[1] + ny * start_width / 2),
                (end[0] + nx * end_width / 2, end[1] + ny * end_width / 2),
                (end[0] - nx * end_width / 2, end[1] - ny * end_width / 2),
                (start[0] - nx * start_width / 2, start[1] - ny * start_width / 2),
            ]
            pixels = [self.p(*point) for point in polygon]
            self.d.polygon(pixels, fill=fill, outline=outline)
            self.d.line(pixels + [pixels[0]], fill=outline, width=self.w(0.007), joint="curve")
        if joint_radius > 0 and len(pts) == 3:
            self.ellipse(*pts[1], joint_radius, joint_radius, fill=fill, outline=outline, width=0.006)


def draw_person(layer, obj, t):
    """Composite one character onto `layer`. obj x/y is the feet position."""
    preset = obj.get("preset", "boy")
    look_cfg = {**PRESETS.get(preset, PRESETS["boy"]), **resolve_profile(preset, obj.get("performance")), **obj}
    act = acting_at(look_cfg, t)
    # `look` is in screen space; a mirrored character is drawn facing the other way.
    look_cfg["look"] = act["look"] * (-1 if act["facing"] < 0 else 1)
    look_cfg["walk"] = act["walk"]
    look_cfg["_blink"] = act["blink"]
    look_cfg.update({"_facial_" + key: value for key, value in resolve_facial_state(look_cfg, t).items()})
    size = float(obj.get("size", 180))
    headroom = max([float(a.get("jump", 0)) for a in obj.get("actions", [])] + [0.0])
    half_w, top, bottom = 0.6, 1.2 + headroom, 0.08
    ss = SS if size <= 600 else 2  # close-ups are large enough already
    canvas = Image.new("RGBA", (math.ceil(size * half_w * 2 * ss), math.ceil(size * (top + bottom) * ss)), (0, 0, 0, 0))
    pen = _Pen(ImageDraw.Draw(canvas), size * half_w * ss, size * top * ss, size * ss)
    pen.img = canvas
    shrink = 1 - min(0.5, act["jump"] * 1.5)
    pen.ellipse(0, 0, 0.22 * shrink, 0.028 * shrink, fill=(20, 30, 40, 60))
    if act["sit"] > 0.5 and look_cfg.get("seat", True):
        _stool(pen, look_cfg, preset)
    pen.oy -= act["jump"] * pen.k
    (_draw_side if act["view"] == "side" else _draw)(pen, look_cfg, t, act)
    if act["facing"] < 0:
        canvas = canvas.transpose(Image.Transpose.FLIP_LEFT_RIGHT)
    out_w = max(1, round(canvas.width / ss * act["turn"]))
    # BOX averages the supersampled pixels: same smooth edges as LANCZOS, much faster.
    canvas = canvas.resize((out_w, canvas.height // ss), Image.Resampling.BOX)
    full = Image.new("RGBA", layer.size, (0, 0, 0, 0))
    full.paste(canvas, (round(float(obj["x"]) - out_w / 2), round(float(obj["y"]) - size * top)))
    layer.alpha_composite(full)


def _stool(pen, o, preset):
    wood = o.get("seat_color", "#9A6A43")
    seat_y = anatomy.body(preset)["hip"] + SIT_DROP + 0.025
    for x in (-0.15, 0.11):
        pen.d.rectangle(pen.box(x, seat_y, x + 0.04, 0.0), fill="#6F4A2E")
    pen.d.rounded_rectangle(pen.box(-0.18, seat_y, 0.18, seat_y + 0.05), radius=pen.w(0.015), fill=wood)


def _held(pen, item, x, y, line):
    """Small object centred on the hand."""
    edge = pen.w(0.007)
    if item == "book":
        pen.d.rounded_rectangle(pen.box(x - 0.07, y - 0.09, x + 0.07, y + 0.03), radius=pen.w(0.01),
                                fill="#D9485F", outline=line, width=edge)
        pen.d.rectangle(pen.box(x - 0.045, y - 0.065, x + 0.045, y - 0.045), fill="#F7F1E3")
    elif item == "ball":
        pen.ellipse(x, y - 0.05, 0.075, 0.075, fill="#E4572E", outline=line)
        pen.ellipse(x - 0.025, y - 0.075, 0.018, 0.018, fill="#FFD7C9")
    elif item == "flower":
        pen.line([(x, y), (x + 0.02, y - 0.13)], "#3C7A47", 0.014)
        for k in range(5):
            a = k * math.tau / 5
            pen.ellipse(x + 0.02 + 0.028 * math.cos(a), y - 0.15 + 0.028 * math.sin(a), 0.025, 0.025, fill="#F06BA8")
        pen.ellipse(x + 0.02, y - 0.15, 0.018, 0.018, fill="#FFD35A")
    elif item == "cup":
        pen.ellipse(x + 0.05, y - 0.035, 0.025, 0.025, outline=line, width=0.01)
        pen.d.rounded_rectangle(pen.box(x - 0.045, y - 0.08, x + 0.045, y + 0.015), radius=pen.w(0.015),
                                fill="#F7F1E3", outline=line, width=edge)
    elif item == "phone":
        pen.d.rounded_rectangle(pen.box(x - 0.03, y - 0.1, x + 0.03, y + 0.02), radius=pen.w(0.012),
                                fill="#1F2430", outline=line, width=edge)
        pen.d.rectangle(pen.box(x - 0.02, y - 0.085, x + 0.02, y), fill="#7CC6F2")
    elif item == "bag":
        pen.d.arc(pen.box(x - 0.04, y - 0.02, x + 0.04, y + 0.08), 180, 360, fill=line, width=pen.w(0.012))
        pen.d.rounded_rectangle(pen.box(x - 0.075, y + 0.03, x + 0.075, y + 0.15), radius=pen.w(0.025),
                                fill="#C98A3D", outline=line, width=edge)




def _catmull(p0, p1, p2, p3, u):
    return tuple(0.5 * (2 * b + (c - a) * u + (2 * a - 5 * b + 4 * c - d) * u * u
                        + (3 * b - a - 3 * c + d) * u ** 3)
                 for a, b, c, d in zip(p0, p1, p2, p3))


def _spline(pts, steps=6):
    n = len(pts)
    return [_catmull(pts[i - 1], pts[i], pts[(i + 1) % n], pts[(i + 2) % n], k / steps)
            for i in range(n) for k in range(steps)]


def _shade(colour, factor):
    """Darken (<1) or lighten (>1) a colour."""
    r, g, b = (ImageColor.getrgb(colour) if isinstance(colour, str) else colour)[:3]
    if factor <= 1:
        return (round(r * factor), round(g * factor), round(b * factor))
    mix = factor - 1
    return tuple(round(c + (255 - c) * mix) for c in (r, g, b))


def _turn(points, centre, angle):
    cos, sin = math.cos(angle), math.sin(angle)
    return [(centre[0] + (x - centre[0]) * cos - (y - centre[1]) * sin,
             centre[1] + (x - centre[0]) * sin + (y - centre[1]) * cos) for x, y in points]


def _draw_shoe(pen, foot, shoe, line, side_view=False, pitch=0.0):
    """Draw a shaped shoe with a distinct heel, instep and toe."""
    cx, cy = foot[0], foot[1] + 0.014
    if side_view:
        upper = [(cx - 0.038, cy - 0.022), (cx + 0.008, cy - 0.022), (cx + 0.045, cy - 0.004),
                 (cx + 0.085, cy + 0.006), (cx + 0.094, cy + 0.022), (cx + 0.03, cy + 0.027),
                 (cx - 0.04, cy + 0.024)]
    else:
        upper = [(cx - 0.03, cy - 0.024), (cx + 0.03, cy - 0.024), (cx + 0.044, cy + 0.004),
                 (cx + 0.042, cy + 0.024), (cx, cy + 0.028), (cx - 0.042, cy + 0.024),
                 (cx - 0.044, cy + 0.004)]
    reach = (cx + 0.088) if side_view else (cx + 0.036)
    sole = [(cx - 0.036, cy + 0.019), (reach, cy + 0.019)]
    if side_view:
        upper, sole = _turn(upper, foot, pitch), _turn(sole, foot, pitch)
    pen.blob(upper, shoe, line)
    pen.line(sole, _shade(shoe, 1.3), 0.005)


def _draw_foot(pen, o, foot, c, side_view=False, pitch=0.0):
    if not o.get("barefoot"):
        _draw_shoe(pen, foot, c["shoe"], c["line"], side_view=side_view, pitch=pitch)
        return
    x, y = foot[0], foot[1] + 0.016
    if side_view:
        shape = [(x - 0.028, y - 0.022), (x + 0.012, y - 0.024), (x + 0.045, y), (x + 0.085, y + 0.012),
                 (x + 0.08, y + 0.026), (x - 0.03, y + 0.026)]
    else:
        shape = [(x - 0.024, y - 0.024), (x + 0.024, y - 0.024), (x + 0.038, y + 0.014),
                 (x + 0.028, y + 0.028), (x - 0.028, y + 0.028), (x - 0.038, y + 0.014)]
    if side_view:
        shape = _turn(shape, foot, pitch)
    pen.blob(shape, c["skin"], c["line"])
    if not side_view:
        for k in (-0.014, 0.0, 0.014):
            pen.line([(x + k, y + 0.015), (x + k, y + 0.026)], c["line"], 0.003, round_ends=False)


# Bend at the knuckle, middle and tip joints (radians), index finger to little finger.
_CURL = {
    "relaxed": ((0.10, 0.28, 0.24), (0.16, 0.38, 0.32), (0.22, 0.46, 0.38), (0.28, 0.52, 0.42)),
    "open":    ((0.02, 0.05, 0.05), (0.02, 0.06, 0.06), (0.04, 0.08, 0.08), (0.06, 0.12, 0.10)),
    "flat":    ((0.03, 0.08, 0.06),) * 4,
    "loose":   ((0.20, 0.55, 0.50), (0.35, 0.85, 0.70), (0.45, 1.00, 0.80), (0.55, 1.10, 0.85)),
}
_HAND_SHAPE = {"swing": "relaxed", "idle": "relaxed", "wave": "open", "cheer": "open", "shrug": "open",
               "explain": "open", "clap": "flat", "hands_on_hips": "flat", "think": "loose", "point": "point",
               "hold": "hold"}
_PALM_UP_OR_OUT = ("wave", "cheer", "shrug", "explain")


def _draw_hand(pen, wrist, elbow, skin, line, pose="idle", side_view=False, thumb=1):
    """A palm with four three-jointed fingers and a two-jointed thumb.

    `thumb` is +1 or -1: which side of the forearm the thumb sits on.
    """
    dx, dy = wrist[0] - elbow[0], wrist[1] - elbow[1]
    length = math.hypot(dx, dy)
    if length < 1e-6:
        dx, dy, length = 0.0, 1.0, 1.0
    ux, uy = dx / length, dy / length
    px, py = -uy, ux
    k = (0.78 if side_view else 1.0) * thumb
    shape = _HAND_SHAPE.get(pose, "relaxed")
    crease = (_shade(skin, 0.76) if isinstance(skin, str)
              else tuple(round(channel * 0.76) for channel in skin[:3]))

    def point(forward, across):
        """`across` is negative towards the thumb."""
        return (wrist[0] + ux * forward + px * across * k,
                wrist[1] + uy * forward + py * across * k)

    def digit(root, spread, lengths, bends, widths):
        """Walk the finger bones; each joint folds further towards the thumb side."""
        forward, across = root
        angle, chain = spread, [point(forward, across)]
        for bone, bend in zip(lengths, bends):
            angle -= bend * 0.62
            reach = bone * (0.55 + 0.45 * math.cos(min(bend, math.pi / 2)))
            forward, across = forward + math.cos(angle) * reach, across + math.sin(angle) * reach
            chain.append(point(forward, across))
        pen.chain(chain, widths, skin, line, edge=0.0030)
        return chain

    fingers = ((-0.0165, (0.021, 0.015, 0.012)), (-0.0055, (0.024, 0.017, 0.013)),
               (0.0055, (0.022, 0.016, 0.013)), (0.0160, (0.018, 0.013, 0.011)))
    widths = (0.0118, 0.0108, 0.0098, 0.0086)
    spread = {"open": (-0.15, -0.04, 0.07, 0.20), "flat": (0.0, 0.0, 0.0, 0.02)}.get(shape, (-0.05, 0.0, 0.03, 0.07))
    folded = []
    for i, (across, bones) in enumerate(fingers):
        root = (0.036, across)
        if shape == "point" and i == 0:
            digit(root, -0.02, (0.030, 0.022, 0.018), (0.0, 0.02, 0.02), widths)
        elif shape == "point":
            folded.append(across)
        elif shape == "hold":
            # Curl back across the prop, which is centred on the wrist.
            pen.chain([point(0.036, across), point(0.012, across * 1.3), point(-0.014, across * 1.45),
                       point(-0.027, across * 1.25)], widths, skin, line, edge=0.0036)
        else:
            chain = digit(root, spread[i], bones, _CURL[shape][i], widths)
            if shape in ("open", "relaxed"):  # crease at the middle joint
                (jx, jy), (nx, ny) = chain[1], chain[2]
                size = math.hypot(nx - jx, ny - jy) or 1.0
                ax, ay = -(ny - jy) / size * 0.0032, (nx - jx) / size * 0.0032
                pen.line([(jx - ax, jy - ay), (jx + ax, jy + ay)], crease, 0.0022, round_ends=False)

    palm = [point(-0.008, -0.019), point(0.012, -0.025), point(0.038, -0.023),
            point(0.043, 0.0), point(0.037, 0.022), point(0.012, 0.024), point(-0.008, 0.019)]
    pen.blob(palm, skin, line, width=0.0040)
    pen.blob([point(-0.002, -0.016), point(0.035, -0.018), point(0.035, 0.018), point(-0.002, 0.016)], skin)
    for across in folded:  # fingers folded into the palm show as rounded knuckles
        pen.chain([point(0.036, across), point(0.050, across * 1.02), point(0.038, across * 0.9)],
                  (0.0118, 0.0112, 0.0095), skin, line, edge=0.0030)

    if shape == "hold":
        pen.chain([point(0.008, -0.018), point(-0.006, -0.036), point(-0.028, -0.016)],
                  (0.017, 0.013, 0.010), skin, line, edge=0.0036)
    else:
        if shape == "point":  # the thumb wraps over the folded fingers
            joints = [point(0.010, -0.018), point(0.033, -0.028), point(0.045, -0.010)]
        elif shape == "open":
            joints = [point(0.008, -0.018), point(0.027, -0.038), point(0.047, -0.046)]
        elif shape == "flat":
            joints = [point(0.008, -0.018), point(0.028, -0.031), point(0.050, -0.032)]
        else:
            joints = [point(0.008, -0.018), point(0.030, -0.033), point(0.050, -0.028)]
        pen.chain(joints, (0.0172, 0.0128, 0.0094), skin, line, edge=0.0030)
        pen.blob([point(0.0, -0.014), point(0.014, -0.027), point(0.028, -0.022), point(0.020, -0.006)], skin)


def _front_torso_outline(sway=0.0, shoulder_w=0.118, waist_w=0.078, hip_w=0.092, length=0.28):
    """Symmetric torso contour; y is measured downward from the shoulder line."""
    half = [(shoulder_w * 0.42, -0.016), (shoulder_w * 0.93, 0.008), (shoulder_w, 0.040),
            (shoulder_w * 0.86, length * 0.36), (waist_w, length * 0.66), (hip_w, length)]
    return [(sway - x, y) for x, y in reversed(half)] + [(sway + x, y) for x, y in half]


def _motion(o, t, act):
    walking = bool(o.get("walk"))
    running = walking and act["gait"] == "run"
    phase = t * float(o.get("run_speed", 12) if running else o.get("walk_speed", 8))
    if walking and "_walk_phase" in o:
        phase = o["_walk_phase"]
    gait = math.sin(phase) if walking else 0.0
    if running:
        bob = -abs(math.cos(phase)) * 0.045
    else:
        bob = 0.018 * (1 - abs(math.cos(phase))) - 0.002 if walking else math.sin(t * 2.2) * float(o.get("idle_breath", 0.004))
    return walking, running, phase, gait, bob + SIT_DROP * act["sit"]


def _colours(o):
    return {"line": o.get("outline", "#3A2B2E"), "skin": o.get("skin", "#F1C29B"),
            "shirt": o.get("shirt", o.get("color", "#2563EB")), "pants": o["pants"],
            "hair": o["hair"], "shoe": o.get("shoes", "#2B2522")}


def _draw_arm(pen, joints, wrist_angle, c, o, act, pose, holding, side_view=False, socket=None, way=1):
    shoulder, elbow, hand = joints
    belly = tuple(e + (h - e) * 0.3 for e, h in zip(elbow, hand))
    pen.chain([shoulder, elbow, belly, hand], (0.050, 0.034, 0.038, 0.023), c["skin"], c["line"], edge=0.006)
    _shadow(pen, elbow, hand, 0.010, _shade(c["skin"], 0.88), 0.008)
    reach = 0.62 if o.get("lungi") or o.get("saree") else 0.82
    sleeve_end = tuple(s + (e - s) * reach for s, e in zip(shoulder, elbow))
    pen.chain([shoulder, sleeve_end], (0.050, 0.044), c["shirt"], c["line"], edge=0.006)
    if socket:
        _shoulder_seam(pen, shoulder, sleeve_end, c, *socket)
    else:  # profile: the sleeve head melts into the torso
        pen.ellipse(*shoulder, 0.028, 0.028, fill=c["shirt"])
        pen.line([shoulder, tuple(s + (e - s) * 0.3 for s, e in zip(shoulder, sleeve_end))],
                 c["shirt"], 0.056)
    _shadow(pen, shoulder, sleeve_end, 0.013, _shade(c["shirt"], 0.84), 0.010)
    if o.get("bangles"):
        dx, dy = hand[0] - elbow[0], hand[1] - elbow[1]
        length = math.hypot(dx, dy) or 1.0
        for back in (0.018, 0.033):
            x, y = hand[0] - dx / length * back, hand[1] - dy / length * back
            pen.line([(x - dy / length * 0.016, y + dx / length * 0.016),
                      (x + dy / length * 0.016, y - dx / length * 0.016)], o["bangles"], 0.008)
    if holding:
        _held(pen, act["hold"], hand[0], hand[1], c["line"])
    # The wrist turns independently of the forearm.
    dx, dy = hand[0] - elbow[0], hand[1] - elbow[1]
    a = 0.0 if holding else -wrist_angle
    pivot = (hand[0] - (dx * math.cos(a) - dy * math.sin(a)), hand[1] - (dx * math.sin(a) + dy * math.cos(a)))
    # Hanging palms face the thighs (thumb inwards from behind the hand); raised palms face out.
    thumb = 1 if side_view else (way if pose in _PALM_UP_OR_OUT else -way)
    if side_view:
        thumb = -1 if pose not in _PALM_UP_OR_OUT else 1
    _draw_hand(pen, hand, pivot, c["skin"], c["line"], pose="hold" if holding else pose,
               side_view=side_view, thumb=thumb)


def _shadow(pen, start, end, offset, colour, width):
    """Shade strip on the side of a limb facing away from the light (upper left)."""
    dx, dy = end[0] - start[0], end[1] - start[1]
    length = math.hypot(dx, dy) or 1.0
    nx, ny = -dy / length, dx / length
    if nx + ny < 0:
        nx, ny = -nx, -ny
    pen.line([(start[0] + dx * k + nx * offset, start[1] + dy * k + ny * offset) for k in (0.18, 0.86)],
             colour, width)


def _shoulder_seam(pen, shoulder, sleeve_end, c, neck, side):
    """Join sleeve and shirt into one shoulder: trapezius, deltoid, then arm.

    Only the outer contour and the underarm are outlined, so no border cuts
    across the joint where a real shirt has none.
    """
    dx, dy = sleeve_end[0] - shoulder[0], sleeve_end[1] - shoulder[1]
    length = math.hypot(dx, dy) or 1.0
    dx, dy = dx / length, dy / length
    nx, ny = side * dy, -side * dx  # outer side of the upper arm

    def arm_point(along, across):
        return (shoulder[0] + dx * along + nx * across, shoulder[1] + dy * along + ny * across)

    slope = ((neck[0] + shoulder[0]) / 2, min(neck[1], shoulder[1] - 0.030) + 0.004)
    top = [neck, slope, arm_point(0.0, 0.034), arm_point(length * 0.45, 0.029),
           arm_point(length, 0.022)]
    armpit = (shoulder[0] - side * 0.022, shoulder[1] + 0.042)
    pen.blob(top + [arm_point(length, -0.019), arm_point(length * 0.55, -0.022), armpit,
                    (neck[0], neck[1] + 0.035)], c["shirt"], smooth=False)
    pen.stroke(top, c["line"], 0.0065)
    pen.stroke([armpit, arm_point(length * 0.55, -0.026), arm_point(length, -0.022)], c["line"], 0.0055)


def _gamcha(pen, o, sway, shoulder_y, hip_y, body):
    """Striped village towel over one shoulder."""
    colour, x = o["gamcha"], sway - body["shoulder_w"] * 0.62
    low = shoulder_y + (hip_y - shoulder_y) * 0.82
    pen.blob([(x - 0.028, shoulder_y - 0.008), (x + 0.028, shoulder_y - 0.014), (x + 0.036, low),
              (x - 0.022, low + 0.012)], colour, _shade(colour, 0.6), smooth=False)
    for k in (0.3, 0.72, 0.86):
        y = shoulder_y + (low - shoulder_y) * k
        pen.line([(x - 0.024, y + 0.003), (x + 0.032, y)], _shade(colour, 1.6), 0.007, round_ends=False)


def _wrap_cloth(pen, o, waist_y, legs, half_w, sit, side_view=False):
    """Lungi or saree skirt whose hem follows the legs while walking."""
    colour = o.get("saree") or o["lungi"]
    (_, lk, lf), (_, rk, rf) = legs
    if lk[0] > rk[0]:
        (lk, lf), (rk, rf) = (rk, rf), (lk, lf)

    def hem(knee, foot):
        k = 0.86 * (1 - sit)
        return (knee[0] + (foot[0] - knee[0]) * k, knee[1] + (foot[1] - knee[1]) * k + 0.02 * sit)

    left, right = hem(lk, lf), hem(rk, rf)
    pad = 0.036 if side_view else 0.042
    shape = [(-half_w, waist_y), (half_w, waist_y), (rk[0] + pad, rk[1]), (right[0] + pad, right[1]),
             (left[0] - pad, left[1]), (lk[0] - pad, lk[1])]
    pen.blob(shape, colour, _shade(colour, 0.55), smooth=False)
    if o.get("saree"):
        pen.line([(right[0] + pad, right[1] - 0.012), (left[0] - pad, left[1] - 0.012)], o["border"], 0.022,
                 round_ends=False)
        for k in (-0.35, 0.05, 0.4):
            pen.stroke([(k * half_w, waist_y + 0.02),
                        ((left[0] + right[0]) / 2 + k * 0.1, (left[1] + right[1]) / 2 - 0.035)],
                       _shade(colour, 0.8), 0.005)
    elif side_view:  # the moving silhouette only takes a waist fold
        pen.line([(-half_w, waist_y + 0.008), (half_w, waist_y + 0.008)], _shade(colour, 0.7), 0.018,
                 round_ends=False)
    else:  # checked lungi
        light = _shade(colour, 1.35)
        for k in (0.3, 0.55, 0.8):
            y0, y1 = waist_y + (left[1] - waist_y) * k, waist_y + (right[1] - waist_y) * k
            x0, x1 = -half_w + (left[0] - pad + half_w) * k, half_w + (right[0] + pad - half_w) * k
            pen.line([(x0, y0), (x1, y1)], light, 0.005, round_ends=False)
        for k in (-0.5, 0.0, 0.5):
            pen.line([(k * half_w, waist_y + 0.012),
                      ((left[0] + right[0]) / 2 + k * (right[0] - left[0] + pad), (left[1] + right[1]) / 2 - 0.008)],
                     light, 0.005, round_ends=False)
        pen.line([(-half_w, waist_y + 0.008), (half_w, waist_y + 0.008)], _shade(colour, 0.7), 0.018,
                 round_ends=False)


def _patches(pen, o, x, y, half_w):
    """Two hand-stitched cloth patches."""
    for (dx, dy, w), colour in zip(((-0.55, 0.0, 0.030), (0.45, 0.075, 0.024)), o["patches"]):
        left, top = x + dx * half_w, y + dy
        pen.blob([(left - w, top - 0.022), (left + w, top - 0.026), (left + w * 0.9, top + 0.024),
                  (left - w * 1.1, top + 0.022)], colour, _shade(colour, 0.6), smooth=False)
        for k in (-0.5, 0.5):
            pen.line([(left + k * w, top - 0.033), (left + k * w, top - 0.016)], "#EFE7D2", 0.004, round_ends=False)


def _apron(pen, o, x, shoulder_y, hip_y, half_w, sit):
    colour = o["apron"]
    top, low = shoulder_y + 0.11, hip_y + 0.13 * (1 - sit * 0.8)
    for side in (-1, 1):
        pen.line([(x + side * half_w * 0.6, top), (x + side * half_w * 0.35, shoulder_y)], _shade(colour, 0.7), 0.012)
    pen.blob([(x - half_w * 0.65, top), (x + half_w * 0.65, top), (x + half_w, low), (x - half_w, low)],
             colour, _shade(colour, 0.6), smooth=False)
    pen.line([(x - half_w * 0.82, hip_y - 0.03), (x + half_w * 0.82, hip_y - 0.03)], _shade(colour, 0.7), 0.014,
             round_ends=False)


def _orna(pen, o, x, shoulder_y, shoulder_w):
    colour = o["orna"]
    pen.stroke([(x - shoulder_w * 0.68, shoulder_y), (x - shoulder_w * 0.3, shoulder_y + 0.10),
                (x, shoulder_y + 0.125), (x + shoulder_w * 0.3, shoulder_y + 0.10),
                (x + shoulder_w * 0.68, shoulder_y)], colour, 0.04)


def _id_card(pen, x, shoulder_y):
    for side in (-1, 1):
        pen.line([(x + side * 0.036, shoulder_y), (x, shoulder_y + 0.13)], "#1D4E89", 0.008)
    pen.blob([(x - 0.028, shoulder_y + 0.128), (x + 0.028, shoulder_y + 0.128), (x + 0.028, shoulder_y + 0.182),
              (x - 0.028, shoulder_y + 0.182)], "#F7F9FC", "#1D4E89", smooth=False)
    pen.line([(x - 0.016, shoulder_y + 0.163), (x + 0.016, shoulder_y + 0.163)], "#5A6B85", 0.006, round_ends=False)


def _headwear(pen, o, hr, cy):
    def pts(values):
        return [(x * hr, cy + y * hr) for x, y in values]

    if o.get("cap"):  # work scarf tied over the hair
        colour = o["cap"]
        pen.blob(pts([(-1.09, -0.52), (-0.98, -1.04), (-0.45, -1.33), (0.15, -1.38), (0.75, -1.18),
                      (1.09, -0.52), (0.55, -0.80), (0, -0.86), (-0.55, -0.80)]), colour, _shade(colour, 0.6))
        pen.blob(pts([(-0.98, -0.80), (-1.42, -0.55), (-1.3, -0.15), (-1.02, -0.55)]), colour, _shade(colour, 0.6))
    if o.get("topi"):
        colour = o["topi"]
        pen.blob(pts([(-0.86, -0.82), (-0.66, -1.24), (0, -1.40), (0.66, -1.24), (0.86, -0.82),
                      (0, -0.94)]), colour, _shade(colour, 0.55))
    if o.get("helmet"):
        colour = o["helmet"]
        pen.blob(pts([(-1.14, -0.66), (-0.92, -1.22), (-0.42, -1.48), (0.42, -1.48), (0.92, -1.22),
                      (1.14, -0.66), (0, -0.80)]), colour, _shade(colour, 0.55))
        pen.line(pts([(-1.32, -0.64), (0, -0.82), (1.32, -0.64)]), _shade(colour, 0.8), hr * 0.16)
        pen.line(pts([(0, -1.46), (0, -0.86)]), _shade(colour, 0.8), hr * 0.12)
    if o.get("basket"):  # a load carried on the head
        cane = o["basket"]
        for dx, dy, r, fill in ((-0.6, -1.9, 0.34, "#C65D3B"), (0.0, -2.02, 0.4, "#7FA34A"), (0.62, -1.9, 0.33, "#D9A23B")):
            pen.ellipse(dx * hr, cy + dy * hr, r * hr, r * hr * 0.85, fill=fill, outline=_shade(fill, 0.6))
        pen.blob(pts([(-1.42, -1.86), (1.42, -1.86), (0.86, -1.14), (-0.86, -1.14)]), cane, _shade(cane, 0.55),
                 smooth=False)
        pen.line(pts([(-1.42, -1.86), (1.42, -1.86)]), _shade(cane, 0.75), hr * 0.14)
        for x in (-0.8, -0.27, 0.27, 0.8):
            pen.line(pts([(x * 1.3, -1.8), (x * 0.9, -1.18)]), _shade(cane, 0.7), hr * 0.04, round_ends=False)
    if o.get("headband"):
        colour = o["gamcha"]
        pen.blob(pts([(-1.08, -0.58), (-0.6, -0.86), (0.2, -0.90), (1.08, -0.60), (1.02, -0.34),
                      (0.3, -0.64), (-0.5, -0.62), (-1.04, -0.32)]), colour, _shade(colour, 0.6))
        pen.blob(pts([(-1.0, -0.45), (-1.45, -0.1), (-1.25, 0.4), (-1.0, -0.15)]), colour, _shade(colour, 0.6))
    if o.get("hat") == "mathal":
        straw, edge = "#D9B46A", "#8A6A34"
        pen.blob(pts([(-1.85, -0.52), (-0.75, -1.18), (0, -1.55), (0.75, -1.18), (1.85, -0.52),
                      (0.9, -0.68), (0, -0.74), (-0.9, -0.68)]), straw, edge, smooth=False)
        for x in (-1.2, -0.55, 0.1, 0.75, 1.3):
            pen.line(pts([(0, -1.5), (x, -0.66)]), edge, hr * 0.03, round_ends=False)


def _ghomta_back(pen, o, hr, cy, line):
    """Saree end drawn over the head, behind the face."""
    colour = o["saree"]
    shape = [(0, -1.36), (0.98, -1.10), (1.36, -0.28), (1.34, 0.72), (1.58, 1.55), (0.7, 1.75),
             (0, 1.6), (-0.7, 1.75), (-1.58, 1.55), (-1.34, 0.72), (-1.36, -0.28), (-0.98, -1.10)]
    pen.blob([(x * hr, cy + y * hr) for x, y in shape], colour, line)


def _ghomta_front(pen, o, hr, cy):
    edge = [(-1.14, 0.5), (-1.15, -0.45), (-0.82, -0.98), (0, -1.17), (0.82, -0.98), (1.15, -0.45), (1.14, 0.5)]
    pts = [(x * hr, cy + y * hr) for x, y in edge]
    pen.stroke(pts, o["saree"], hr * 0.26)
    pen.stroke(pts, o["border"], hr * 0.11)


def _draw(pen, o, t, act):
    c = _colours(o)
    line, skin, shirt = c["line"], c["skin"], c["shirt"]
    preset = o.get("preset", "boy")
    body = anatomy.body(preset)
    hr = float(o["head"])
    style = o["hair_style"]
    previous, pose, mix, expression = state_at(o, t)

    walking, running, phase, gait, bob = _motion(o, t, act)
    mechanics = resolve_body_mechanics(o, t, walking, running, gait)
    stride, step = (0.15, 0.11) if running else (0.09, 0.05)
    stride *= mechanics["stride_scale"]
    step *= mechanics["stride_scale"]
    sit = act["sit"]
    hip_y = body["hip"] + bob
    shoulder_y = body["shoulder"] + bob + mechanics["breath"] * 0.55
    head_cy = (anatomy.head_center(preset, hr) + bob + act["head_nod"] * hr
               + mechanics["breath"] * 0.18)
    shift = gaitlib.stance_shift(o, t, walking, sit)
    talk = gaitlib.speech_level(o, t)
    yaw = max(-1.0, min(1.0, float(o.get("look", 0)) / 32.0))  # head turned towards someone
    sway = mechanics["torso_sway"] + shift + yaw * 0.018  # chest leans to the listener
    head_cy += talk * 0.005 * math.sin(t * 5.4)
    head_pen = _Pen(pen.d, pen.ox + (mechanics["head_lag"] + shift * 0.8) * pen.k, pen.oy, pen.k)

    # Hair that falls behind the body.
    if not o.get("ghomta"):
        _hair_back(head_pen, style, c["hair"], hr, head_cy, line, t, phase)

    # Legs: the swinging foot lifts off the ground.
    legs = []
    for side in (-1, 1):
        lift = max(0.0, math.cos(phase) * side) * step if walking else 0.0
        lift += act["jump"] * 0.35
        legs.append(anatomy.front_leg(preset, side, gait * side, stride, lift, sit, bob, walking, shift))
    for side, (hip, knee, foot) in zip((-1, 1), legs):
        pen.chain([(hip[0], hip[1] + 0.022), knee, foot], (0.078, 0.060, 0.044),
                  skin if o.get("lungi") or o.get("saree") else c["pants"], line)
        leg_colour = skin if o.get("lungi") or o.get("saree") else c["pants"]
        _shadow(pen, knee, foot, 0.014, _shade(leg_colour, 0.85), 0.012)
        _draw_foot(pen, o, foot, c, pitch=gaitlib.foot_pitch(phase, side, walking) * 0.5)

    if sit > 0.5:  # lap: both thighs seen end-on
        (_, lk, _), (_, rk, _) = legs
        pen.blob([(-body["hip_w"], hip_y), (body["hip_w"], hip_y), (rk[0] + 0.035, rk[1] + 0.02),
                  (rk[0] - 0.03, rk[1] + 0.035), (0, hip_y + 0.05), (lk[0] + 0.03, lk[1] + 0.035),
                  (lk[0] - 0.035, lk[1] + 0.02)], c["pants"], line)

    # Neck, then torso.
    neck_w = hr * 0.30
    chin = head_cy + hr * 0.8
    pen.blob([(sway - neck_w, chin), (sway + neck_w, chin), (sway + neck_w * 1.15, shoulder_y + 0.015),
              (sway - neck_w * 1.15, shoulder_y + 0.015)], skin, line, smooth=False)
    pen.blob([(sway - neck_w, chin), (sway + neck_w, chin), (sway + neck_w, head_cy + hr * 1.16),
              (sway, head_cy + hr * 1.22), (sway - neck_w, head_cy + hr * 1.16)], _shade(skin, 0.86))
    torso = [(x, shoulder_y + y) for x, y in _front_torso_outline(
        sway, body["shoulder_w"] * 0.86 * (1 - 0.1 * abs(yaw)), body["waist_w"], body["hip_w"], hip_y - shoulder_y + 0.025)]
    pen.blob(torso, shirt, line, smooth=False)
    pen.stroke([(sway + body["shoulder_w"] * 0.78, shoulder_y + 0.055),
                (sway + body["waist_w"] * 0.76, shoulder_y + (hip_y - shoulder_y) * 0.64),
                (sway + body["hip_w"] * 0.78, hip_y)], _shade(shirt, 0.86), 0.022)
    wrapped = bool(o.get("lungi") or o.get("saree"))
    if wrapped:
        _wrap_cloth(pen, o, hip_y - 0.015, legs, body["hip_w"] * 1.04, sit)
    if body["tunic"] and not wrapped:
        top, low = hip_y - 0.01, hip_y + body["tunic"] * (1 - sit * 0.75)
        w = body["hip_w"]
        pen.blob([(sway - w, top), (sway + w, top), (sway + w * 1.28, low),
                  (sway, low + 0.014), (sway - w * 1.28, low)], shirt, line, smooth=False)
        pen.line([(sway - w * 0.96, top), (sway + w * 0.96, top)], shirt, 0.022, round_ends=False)
        for side in (-1, 1):
            pen.stroke([(sway + side * w * 0.45, top + 0.03), (sway + side * w * 0.62, low - 0.008)],
                       _shade(shirt, 0.82), 0.005)
        pen.line([(sway - w * 1.22, low - 0.012), (sway, low + 0.001), (sway + w * 1.22, low - 0.012)],
                 _shade(shirt, 1.45), 0.007, round_ends=False)
    elif not wrapped:
        pen.line([(sway - body["hip_w"], hip_y + 0.002), (sway + body["hip_w"], hip_y + 0.002)],
                 _shade(c["pants"], 0.7), 0.016, round_ends=False)
    # Collar, placket and folds give the clothing volume.
    chest = sway + yaw * 0.022  # collar and buttons show which way the body faces
    pen.blob([(sway - neck_w * 1.05, shoulder_y - 0.014), (chest, shoulder_y + 0.036),
              (sway + neck_w * 1.05, shoulder_y - 0.014)], skin, smooth=False)
    pen.line([(sway - neck_w * 1.3, shoulder_y - 0.014), (chest, shoulder_y + 0.042),
              (sway + neck_w * 1.3, shoulder_y - 0.014)], _shade(shirt, 1.4), 0.012, round_ends=False)
    pen.line([(chest, shoulder_y + 0.05), (chest, shoulder_y + 0.15)], _shade(shirt, 0.78), 0.004)
    for side in (-1, 1):
        pen.stroke([(sway + side * body["waist_w"] * 0.95, hip_y - 0.085),
                    (sway + side * body["waist_w"] * 0.35, hip_y - 0.062)], _shade(shirt, 0.82), 0.006)

    if o.get("patches"):
        _patches(pen, o, sway, shoulder_y + 0.11, body["waist_w"])
    if o.get("apron"):
        _apron(pen, o, sway, shoulder_y, hip_y, body["hip_w"] * 0.98, sit)
    if o.get("orna"):
        _orna(pen, o, sway, shoulder_y, body["shoulder_w"])
    if o.get("id_card"):
        _id_card(pen, sway, shoulder_y)

    if o.get("saree"):  # anchal across the chest to the left shoulder
        pen.blob([(sway - body["shoulder_w"] * 0.98, shoulder_y + 0.004),
                  (sway - body["shoulder_w"] * 0.45, shoulder_y - 0.018),
                  (sway + body["hip_w"] * 1.02, hip_y - 0.04), (sway + body["waist_w"] * 0.3, hip_y)],
                 o["saree"], line, smooth=False)
        pen.line([(sway - body["shoulder_w"] * 0.45, shoulder_y - 0.014),
                  (sway + body["hip_w"] * 0.98, hip_y - 0.042)], o["border"], 0.016, round_ends=False)

    # Head, drawn on its own layer so it can tilt around the neck.
    body_pen, tilt_layer = head_pen, None
    if pen.img is not None:
        tilt_layer = Image.new("RGBA", pen.img.size, (0, 0, 0, 0))
        head_pen = _Pen(ImageDraw.Draw(tilt_layer), head_pen.ox, head_pen.oy, head_pen.k)
    if o.get("ghomta"):
        _ghomta_back(head_pen, o, hr, head_cy, line)
    for side in (-1, 1):
        ear = -yaw * hr * 0.24  # turning hides the far ear and shows the near one
        head_pen.ellipse(side * hr * 0.97 + ear, head_cy + hr * 0.1, hr * 0.15, hr * 0.22, fill=skin, outline=line)
        if side * yaw < 0.35:
            head_pen.stroke([(side * hr * 1.01 + ear, head_cy), (side * hr * 1.06 + ear, head_cy + hr * 0.1),
                             (side * hr * 0.98 + ear, head_cy + hr * 0.2)], _shade(skin, 0.8), hr * 0.035)
    jaw = _jaw_drop(o)
    head_pen.blob([(x * hr * 0.96 + yaw * hr * 0.17 * max(0.0, y),
                    head_cy + y * hr + jaw * hr * max(0.0, y - 0.35))
                   for x, y in _front_head_outline()],
                  skin, line, width=0.007)
    head_pen.stroke([(x * hr * 0.87, head_cy + y * hr * 0.93) for x, y in
                     [(0.97, -0.2), (0.94, 0.30), (0.78, 0.66), (0.50, 0.91), (0.16, 1.02)]],
                    _shade(skin, 0.91), hr * 0.085)
    turned = _Pen(head_pen.d, head_pen.ox + yaw * hr * 0.15 * head_pen.k, head_pen.oy, head_pen.k)
    _hair_front(turned, style, c["hair"], hr, head_cy)
    face_pen = _Pen(head_pen.d, head_pen.ox + yaw * hr * 0.33 * head_pen.k, head_pen.oy, head_pen.k)
    face_pen.img = head_pen.img
    _face(face_pen, o, t, expression, hr, head_cy, line, c["hair"], yaw)
    if o.get("ghomta"):
        _ghomta_front(head_pen, o, hr, head_cy)
    _headwear(head_pen, o, hr, head_cy)
    if tilt_layer is not None:
        neck = head_pen.p(0.0, head_cy + hr * 1.05)
        tilt = gaitlib.head_tilt(o, t) + talk * 2.2 * math.sin(t * 3.1) - yaw * 2.0
        tilt_layer = tilt_layer.rotate(tilt, resample=Image.Resampling.BICUBIC, center=neck)
        pen.img.alpha_composite(tilt_layer)
    head_pen = body_pen

    # Arms go last so gestures can pass in front of the face.
    for index, side in enumerate((-1, 1)):
        shoulder = (side * body["shoulder_w"] * 0.80 * (1 - 0.1 * abs(yaw)) + sway, shoulder_y + 0.035)
        *joints, wrist = arm_joints(o, POSES, t, previous, pose, index, shoulder, side,
                                    walking=walking, running=running, phase=phase,
                                    stride_scale=mechanics["stride_scale"])
        holding = side == 1 and bool(act["hold"])
        neck = (sway + side * hr * 0.36, shoulder_y - 0.015)
        _draw_arm(pen, joints, wrist, c, o, act, pose if mix > 0.5 else previous, holding,
                  socket=(neck, side), way=side)
        if o.get("saree") and side == -1:  # anchal falls over the left shoulder
            w, hip_w = body["shoulder_w"], body["hip_w"]
            outer = ((sway - w * 0.98, shoulder_y + 0.004), (sway + body["waist_w"] * 0.3, hip_y))
            inner = ((sway - w * 0.45, shoulder_y - 0.018), (sway + hip_w * 1.02, hip_y - 0.04))

            def along(edge, k):
                return tuple(p + (q - p) * k for p, q in zip(*edge))

            pen.blob([outer[0], inner[0], along(inner, 0.42), along(outer, 0.42)], o["saree"], smooth=False)
            pen.line([outer[0], along(outer, 0.42)], line, 0.005, round_ends=False)
            pen.line([inner[0], along(inner, 0.42)], o["border"], 0.016, round_ends=False)
    if o.get("gamcha") and not o.get("headband"):
        _gamcha(pen, o, sway, shoulder_y, hip_y, body)


def _locks(pen, hr, cy, colour, paths, width=0.045):
    for path in paths:
        pen.stroke([(x * hr, cy + y * hr) for x, y in path], colour, hr * width)


def _hair_back(pen, style, hair, hr, head_cy, line, t, phase):
    def shape(points):
        pen.blob([(x * hr, head_cy + y * hr) for x, y in points], hair, line)

    drift = math.sin(t * 2.4 + phase * 0.2) * 0.05
    if style == "long":
        shape([(0, -1.2), (0.85, -0.98), (1.2, -0.2), (1.22, 0.75), (1.42 + drift, 1.65),
               (1.05, 2.08), (0.55, 1.82), (0, 1.9), (-0.55, 1.82), (-1.05, 2.08),
               (-1.42 + drift, 1.65), (-1.22, 0.75), (-1.2, -0.2), (-0.85, -0.98)])
        _locks(pen, hr, head_cy, _shade(hair, 1.22),
               [[(s * 1.08, 0.1), (s * 1.06, 0.95), (s * 1.2, 1.72)] for s in (-1, 1)])
    elif style == "ponytail":
        shape([(-0.75, -0.7), (-1.35, -0.55), (-1.68 + drift, 0.25), (-1.5 + drift, 1.05),
               (-1.22 + drift * 2, 1.55), (-1.2, 0.9), (-1.02, 0.25), (-0.8, -0.2)])
        _locks(pen, hr, head_cy, _shade(hair, 1.22),
               [[(-1.3, -0.35), (-1.45, 0.3), (-1.32, 1.05)]])
        pen.ellipse(-hr * 1.05, head_cy - hr * 0.55, hr * 0.16, hr * 0.2, fill="#E4572E", outline=line)
    elif style == "braids":
        for s in (-1, 1):
            for i in range(5):
                pen.ellipse(s * hr * (1.05 + 0.05 * i) + drift * hr * i / 4, head_cy + hr * (0.25 + 0.34 * i),
                            hr * (0.24 - 0.022 * i), hr * 0.23, fill=hair, outline=line, width=0.005)
            pen.ellipse(s * hr * 1.3 + drift * hr, head_cy + hr * 1.87, hr * 0.2, hr * 0.12,
                        fill="#D8343F", outline=line)
    elif style == "bun":
        pen.ellipse(0, head_cy - hr * 1.18, hr * 0.5, hr * 0.42, fill=hair, outline=line)
        _locks(pen, hr, head_cy, _shade(hair, 1.25), [[(-0.3, -1.28), (0.02, -1.45), (0.32, -1.26)]])


def _hair_front(pen, style, hair, hr, cy):
    """The hairline stays above the brows so the eyes are never covered."""
    crown = [(-1.0, -0.30), (-1.03, -0.68), (-0.70, -1.05), (-0.20, -1.19), (0.35, -1.17),
             (0.80, -0.99), (1.04, -0.64), (1.0, -0.30)]
    hairline = {
        "short": [(0.90, -0.36), (0.74, -0.66), (0.40, -0.55), (0.18, -0.72), (-0.12, -0.56),
                  (-0.42, -0.70), (-0.74, -0.60), (-0.90, -0.36)],
        "side": [(0.92, -0.34), (0.76, -0.66), (0.48, -0.82), (0.05, -0.66), (-0.40, -0.60),
                 (-0.75, -0.62), (-0.90, -0.36)],
        "ponytail": [(0.93, -0.12), (0.76, -0.55), (0.45, -0.58), (0.10, -0.66), (-0.30, -0.56),
                     (-0.72, -0.62), (-0.93, -0.12)],
        "long": [(0.93, 0.22), (0.80, -0.30), (0.52, -0.64), (0.14, -0.85), (-0.02, -0.72),
                 (-0.40, -0.62), (-0.76, -0.38), (-0.93, 0.22)],
        "braids": [(0.93, -0.08), (0.76, -0.55), (0.34, -0.74), (0.0, -0.90), (-0.34, -0.74),
                   (-0.76, -0.55), (-0.93, -0.08)],
        "bun": [(0.93, -0.08), (0.76, -0.55), (0.34, -0.76), (0.0, -0.83), (-0.34, -0.76),
                (-0.76, -0.55), (-0.93, -0.08)],
    }.get(style, [])
    pen.blob([(x * hr, cy + y * hr) for x, y in crown + hairline], hair)
    pen.stroke([(x * hr, cy + y * hr) for x, y in crown], _shade(hair, 0.6), hr * 0.04)
    part = 0.35 if style in ("short", "side") else 0.03
    _locks(pen, hr, cy, _shade(hair, 1.25), [
        [(part, -1.08), (part - 0.35, -0.98), (part - 0.75, -0.70)],
        [(part + 0.04, -1.05), (part + 0.28, -0.95), (part + 0.46, -0.74)],
        [(part - 0.05, -0.93), (part - 0.30, -0.83), (part - 0.52, -0.66)],
    ])


def _front_head_outline():
    """Normalized front-view skull contour with cheek width and a tapered jaw."""
    return [
        (0.0, -1.0), (0.42, -0.96), (0.74, -0.82), (0.93, -0.52),
        (1.0, -0.12), (0.94, 0.30), (0.78, 0.66), (0.52, 0.91),
        (0.28, 1.02), (0.0, 1.06), (-0.28, 1.02), (-0.52, 0.91),
        (-0.78, 0.66), (-0.94, 0.30), (-1.0, -0.12), (-0.93, -0.52),
        (-0.74, -0.82), (-0.42, -0.96),
    ]


def _eye(pen, o, ex, ey, half_w, half_h, pupil_dx, hr, line, lashes, side):
    """Almond eye whose iris is clipped by the eyelids."""
    def top(u):
        return -half_h * max(0.0, 1 - u * u) ** 0.65

    def bottom(u):
        return half_h * 0.82 * max(0.0, 1 - u * u) ** 0.8

    us = [i / 8 - 1 for i in range(17)]
    upper = [(ex + u * half_w, ey + top(u)) for u in us]
    lower = [(ex + u * half_w, ey + bottom(u)) for u in reversed(us)]
    pen.blob(upper + lower, "#FFFFFF", smooth=False)

    def disc(cx, cy, r, colour):
        points = []
        for i in range(24):
            a = i * math.tau / 24
            x = max(ex - half_w * 0.96, min(ex + half_w * 0.96, cx + r * math.cos(a)))
            u = (x - ex) / half_w
            points.append((x, max(ey + top(u), min(ey + bottom(u), cy + r * math.sin(a)))))
        pen.blob(points, colour, smooth=False)

    px, r = ex + pupil_dx, hr * 0.094
    iris = o.get("eye_color", "#6B4226")
    disc(px, ey + hr * 0.008, r, _shade(iris, 0.6))
    disc(px, ey + hr * 0.014, r * 0.8, iris)
    disc(px, ey + hr * 0.01, r * 0.46, "#140D0C")
    if half_h > hr * 0.05:
        pen.ellipse(px - hr * 0.03, ey - hr * 0.028, hr * 0.024, hr * 0.024, fill="#FFFFFF")
    pen.line(upper, line, hr * 0.052)
    pen.line(lower[3:-3], _shade(o.get("skin", "#F1C29B"), 0.72), hr * 0.022, round_ends=False)
    pen.stroke([(ex - half_w * 0.85, ey - half_h - hr * 0.035), (ex, ey - half_h - hr * 0.075),
                (ex + half_w * 0.85, ey - half_h - hr * 0.035)],
               _shade(o.get("skin", "#F1C29B"), 0.8), hr * 0.022)
    if lashes:
        outer = ex + side * half_w * 0.88
        pen.line([(outer, ey - half_h * 0.35), (outer + side * hr * 0.085, ey - half_h * 0.35 - hr * 0.06)],
                 line, hr * 0.04)


def _face(pen, o, t, expression, hr, cy, line, hair, yaw=0.0):
    period = float(o.get("blink_period", 3.7))
    blink = max(float(o.get("_blink", 0.0)),
                 1.0 if abs((t + float(o.get("blink_offset", 0.4))) % period - 0.12) < 0.07 else 0.0)
    size = float(o.get("size", 180))
    look = max(-0.07, min(0.07, float(o.get("look", 0)) / max(1.0, size * 0.19)))
    # Eyes are never perfectly still: small jumps of attention every second or two.
    glance = math.floor(t / 1.4 + float(o.get("blink_offset", 0.4)) * 3)
    look += ((glance * 37) % 7 - 3) * 0.006 * (1 - 0.8 * abs(yaw))  # eyes hold on the listener
    skin = o.get("skin", "#F1C29B")
    lashes = anatomy.body(o.get("preset", "boy"))["lashes"]
    brow = _shade(hair, 0.9) if not o.get("old") else "#B9B4AE"
    eye_y = cy - hr * 0.02
    for side in (-1, 1):
        far = abs(yaw) if side * yaw > 0 else 0.0  # the far eye is foreshortened
        ex = side * hr * 0.4 * (1 - 0.22 * far)
        # Laughing eyes close only when facing the camera; talking to someone keeps them open.
        if blink > 0.82 or (expression == "happy" and abs(yaw) < 0.5):
            pen.d.arc(pen.box(ex - hr * 0.18, eye_y - hr * 0.08, ex + hr * 0.18, eye_y + hr * 0.16),
                      200, 340, fill=line, width=pen.w(hr * 0.065))
        else:
            big = 1.16 if expression == "surprised" else 1.0
            eye_height = max(0.025, float(o.get("_facial_eye_open", 1.0)) * (1.0 - blink * 0.9) * (1.0 - 0.65 * float(o.get("_facial_squint", 0.0))))
            _eye(pen, o, ex, eye_y, hr * 0.225 * big * (1 - 0.3 * far), hr * (0.155 if lashes else 0.14) * big * eye_height,
                 look * hr * (1.1 + 0.9 * abs(yaw)), hr, line, lashes, side)
        inner, outer = -0.37, -0.33
        if expression == "angry":
            inner, outer = -0.21, -0.38
        elif expression == "sad":
            inner, outer = -0.38, -0.26
        elif expression == "surprised":
            inner, outer = -0.42, -0.40
        lift = float(o.get("_facial_brow_raise", 0.0)) * 0.18
        lift += gaitlib.speech_level(o, t) * max(0.0, math.sin(t * 2.9)) ** 4 * 0.07  # emphasis
        pen.chain([(side * (1 - 0.22 * far) * hr * 0.19, cy + hr * (inner - lift)),
                   (side * (1 - 0.22 * far) * hr * 0.44, cy + hr * ((inner + outer) / 2 - 0.035 - lift)),
                   (side * (1 - 0.22 * far) * hr * 0.66, cy + hr * (outer - lift))],
                  (hr * 0.08, hr * 0.07, hr * 0.028), brow, brow, edge=0.0)
        pen.ellipse(side * (1 - 0.22 * far) * hr * 0.56, cy + hr * 0.32, hr * 0.15, hr * 0.07, fill=_blush(skin))
    # Nose: a soft side plane, rounded tip and nostrils.
    shadow = _shade(skin, 0.76)
    point = -1 if yaw < -0.2 else 1  # the nose points where the head turns
    tip = hr * (1 + 0.5 * abs(yaw)) * point
    pen.stroke([(0.045 * tip, cy + hr * 0.04), (0.07 * tip, cy + hr * 0.18), (0.12 * tip, cy + hr * 0.26),
                (0.055 * tip, cy + hr * 0.305)], shadow, hr * 0.034)
    pen.stroke([(-hr * 0.11, cy + hr * 0.26), (-hr * 0.045, cy + hr * 0.305), (hr * 0.015, cy + hr * 0.29)],
               shadow, hr * 0.03)
    if o.get("beard"):
        pen.blob([(x * hr, cy + y * hr) for x, y in
                  [(-0.93, 0.22), (-0.66, 0.56), (-0.36, 0.72), (0, 0.80), (0.36, 0.72), (0.66, 0.56),
                   (0.93, 0.22), (0.82, 0.76), (0.50, 1.14), (0, 1.32), (-0.50, 1.14), (-0.82, 0.76)]],
                 o["beard"], _shade(o["beard"], 0.75))
    _mouth(pen, o, t, expression, hr, cy + hr * 0.56, line)
    if o.get("beard"):
        for side in (-1, 1):
            pen.chain([(0, cy + hr * 0.40), (side * hr * 0.22, cy + hr * 0.42), (side * hr * 0.42, cy + hr * 0.53)],
                      (hr * 0.09, hr * 0.085, hr * 0.02), o["beard"], o["beard"], edge=0.0)
    if o.get("glasses"):
        for side in (-1, 1):
            pen.d.rounded_rectangle(pen.box(side * hr * 0.4 - hr * 0.29, eye_y - hr * 0.21,
                                            side * hr * 0.4 + hr * 0.29, eye_y + hr * 0.21),
                                    radius=pen.w(hr * 0.14), outline="#3A3A44", width=pen.w(hr * 0.045))
            pen.line([(side * hr * 0.69, eye_y - hr * 0.04), (side * hr * 0.96, eye_y)], "#3A3A44", hr * 0.045)
        pen.stroke([(-hr * 0.11, eye_y - hr * 0.04), (0, eye_y - hr * 0.09), (hr * 0.11, eye_y - hr * 0.04)],
                   "#3A3A44", hr * 0.045)


def _blush(skin):
    r, g, b = _shade(skin, 1.0)
    return (min(255, r), max(0, g - 34), max(0, b - 22))


def _draw_side(pen, o, t, act):
    """Profile view looking right; `facing: -1` mirrors it."""
    c = _colours(o)
    line, skin, shirt, hair = c["line"], c["skin"], c["shirt"], c["hair"]
    preset = o.get("preset", "boy")
    body = anatomy.body(preset)
    hr = float(o["head"])
    style = o["hair_style"]
    previous, pose, mix, expression = state_at(o, t)
    walking, running, phase, gait, bob = _motion(o, t, act)
    stride, step = (0.2, 0.13) if running else (0.13, 0.05)
    mechanics = resolve_body_mechanics(o, t, walking, running, gait)
    stride *= mechanics["stride_scale"]
    step *= mechanics["stride_scale"]
    lean = mechanics["lean"] + mechanics["torso_sway"]
    sit = act["sit"]
    hip_y = body["hip"] + bob
    shoulder_y = body["shoulder"] + bob + mechanics["breath"] * 0.55
    head_cy = (anatomy.head_center(preset, hr) + bob + act["head_nod"] * hr
               + mechanics["breath"] * 0.18)
    hx = lean * 1.4 + mechanics["head_lag"]

    def at(x, y):
        return (hx + x * hr, head_cy + y * hr)

    drawn = {}

    def leg(way):
        forward, raised = gaitlib.foot_path(phase, way) if walking else (0.0, 0.0)
        lift = raised * step + act["jump"] * 0.35
        pitch = gaitlib.foot_pitch(phase, way, walking)
        hip, knee, foot = anatomy.side_leg(preset, forward, stride, lift, sit, bob, pitch)
        cloth = skin if o.get("lungi") or o.get("saree") else c["pants"]
        pen.chain([hip, knee, foot], (0.092, 0.062, 0.044), cloth if way > 0 else _shade(cloth, 0.82), line)
        _draw_foot(pen, o, foot, c, side_view=True, pitch=pitch)
        drawn[way] = (hip, knee, foot)

    def arm(index, way, near):
        *joints, wrist = arm_joints(o, POSES, t, previous, pose, index, (lean, shoulder_y + 0.04), 1,
                                    side_view=True, walking=walking, running=running, phase=phase,
                                    stride_scale=mechanics["stride_scale"])
        colours = c if near else {**c, "shirt": _shade(shirt, 0.82), "skin": _shade(skin, 0.9)}
        _draw_arm(pen, joints, wrist, colours, o, act, pose, near and bool(act["hold"]), side_view=True)

    arm(0, -1, False)
    leg(-1)
    leg(1)
    wrapped = bool(o.get("lungi") or o.get("saree"))
    if wrapped:
        _wrap_cloth(pen, o, hip_y - 0.015, (drawn[-1], drawn[1]), body["hip_w"] * 0.82, sit, side_view=True)

    drift = math.sin(t * 3 + phase * 0.2) * 0.06 - lean * 1.5
    if style == "long":
        pen.blob([at(*p) for p in [(0.1, -1.15), (-0.85, -0.95), (-1.25, -0.1), (-1.2, 0.8),
                                   (-1.4 + drift, 1.75), (-0.75 + drift, 2.05), (-0.25, 1.4),
                                   (-0.1, 0.2)]], hair, line)
    elif style == "ponytail":
        pen.blob([at(*p) for p in [(-0.8, -0.65), (-1.4, -0.5), (-1.7 + drift, 0.35),
                                   (-1.5 + drift, 1.35), (-1.25, 0.6), (-0.95, -0.15)]], hair, line)
    elif style == "braids":
        for i in range(5):
            pen.ellipse(*at(-0.95 - 0.04 * i + drift * i / 4, 0.2 + 0.34 * i), hr * (0.25 - 0.022 * i),
                        hr * 0.23, fill=hair, outline=line, width=0.005)
        pen.ellipse(*at(-1.15 + drift, 1.83), hr * 0.2, hr * 0.12, fill="#D8343F", outline=line)
    elif style == "bun" and not o.get("ghomta"):
        pen.ellipse(*at(-1.02, -0.62), hr * 0.46, hr * 0.44, fill=hair, outline=line)

    # Torso in profile: chest curve in front, shoulder blade and hips behind.
    chest = body["waist_w"] * 0.98
    pen.blob([(hx - hr * 0.34, head_cy + hr * 0.5), (hx + hr * 0.3, head_cy + hr * 0.5),
              (lean + 0.042, shoulder_y + 0.02), (lean - 0.048, shoulder_y + 0.02)], skin, line, smooth=False)
    pen.blob([(lean - 0.038, shoulder_y - 0.03), (lean + 0.036, shoulder_y - 0.022),
              (lean + chest, shoulder_y + 0.075), (lean * 0.5 + chest * 0.76, hip_y - 0.085),
              (body["hip_w"] * 0.72, hip_y + 0.02), (-body["hip_w"] * 0.82, hip_y + 0.02),
              (lean * 0.5 - chest * 0.66, hip_y - 0.09), (lean - chest * 0.9, shoulder_y + 0.06)],
             shirt, line)
    if o.get("ghomta"):
        pen.blob([at(*p) for p in [(0.1, -1.32), (-0.85, -1.15), (-1.45, -0.45), (-1.35, 0.6),
                                   (-1.55, 1.65), (-0.5, 1.7), (-0.2, 0.3)]], o["saree"], line)
    if body["tunic"] and not wrapped:
        low = hip_y + body["tunic"] * (1 - sit * 0.75)
        w = body["hip_w"] * 0.78
        pen.blob([(-w, hip_y - 0.01), (w * 0.9, hip_y - 0.01), (w * 1.15, low), (-w * 1.2, low)],
                 shirt, line, smooth=False)
        pen.line([(-w * 0.94, hip_y - 0.008), (w * 0.84, hip_y - 0.008)], shirt, 0.02, round_ends=False)

    if o.get("patches"):
        _patches(pen, o, lean, shoulder_y + 0.11, body["waist_w"] * 0.7)
    if o.get("apron"):
        low = hip_y + 0.13 * (1 - sit * 0.8)
        pen.blob([(lean + chest * 0.4, shoulder_y + 0.11), (lean + chest * 1.02, shoulder_y + 0.12),
                  (body["hip_w"] * 0.95, low), (body["hip_w"] * 0.2, low)], o["apron"],
                 _shade(o["apron"], 0.6), smooth=False)
    if o.get("orna"):
        pen.stroke([(lean - 0.03, shoulder_y), (lean + chest * 0.9, shoulder_y + 0.09),
                    (lean - 0.01, shoulder_y + 0.06)], o["orna"], 0.034)
    if o.get("id_card"):
        _id_card(pen, lean + chest * 0.5, shoulder_y)

    # Head in profile: forehead, brow, nose, lips and chin form one contour.
    pen.blob([at(*p) for p in [(0.0, -1.06), (0.62, -0.86), (0.88, -0.45), (0.86, -0.12),
                               (0.93, 0.06), (1.11, 0.30), (0.95, 0.40), (0.97, 0.52),
                               (0.91, 0.60), (0.95, 0.72), (0.84, 0.96), (0.50, 1.04),
                               (0.05, 0.86), (-0.55, 0.62), (-0.92, 0.10), (-0.98, -0.45),
                               (-0.64, -0.90)]], skin, line, width=0.007)
    if o.get("beard"):
        pen.blob([at(*p) for p in [(0.05, 0.45), (0.55, 0.72), (0.96, 0.66), (1.02, 0.90),
                                   (0.66, 1.25), (0.2, 1.05)]], o["beard"], _shade(o["beard"], 0.75))
    front_hair = [(0.86, -0.50), (0.45, -0.66), (0.10, -0.52), (-0.05, -0.18), (-0.02, 0.18),
                  (-0.22, -0.12), (-0.42, 0.12), (-0.55, 0.55), (-0.85, 0.50)]
    pen.blob([at(*p) for p in [(-1.06, -0.05), (-1.08, -0.60), (-0.66, -1.08), (0.05, -1.21),
                               (0.66, -0.99), *front_hair]], hair, _shade(hair, 0.6))
    _locks(pen, hr, head_cy, _shade(hair, 1.25), [])
    for path in ([(0.2, -1.05), (-0.4, -0.9), (-0.82, -0.3)], [(0.45, -0.9), (0.0, -0.78), (-0.35, -0.45)]):
        pen.stroke([at(*p) for p in path], _shade(hair, 1.25), hr * 0.045)
    ear_x, ear_y = at(-0.24, 0.12)
    pen.ellipse(ear_x, ear_y, hr * 0.15, hr * 0.22, fill=skin, outline=line)
    pen.stroke([at(-0.20, 0.0), at(-0.31, 0.11), at(-0.22, 0.22)], _shade(skin, 0.76), hr * 0.035)

    eye_x, eye_y = at(0.58, -0.05)
    period = float(o.get("blink_period", 3.7))
    blink = max(float(o.get("_blink", 0.0)),
                 1.0 if abs((t + float(o.get("blink_offset", 0.4))) % period - 0.12) < 0.07 else 0.0)
    if blink > 0.82 or expression == "happy":
        pen.d.arc(pen.box(eye_x - hr * 0.14, eye_y - hr * 0.08, eye_x + hr * 0.14, eye_y + hr * 0.14),
                  200, 340, fill=line, width=pen.w(hr * 0.065))
    else:
        eye_height = max(0.025, float(o.get("_facial_eye_open", 1.0)) * (1.0 - blink * 0.9) * (1.0 - 0.65 * float(o.get("_facial_squint", 0.0))))
        gaze = max(-0.07, min(0.07, float(o.get("look", 0)) / max(1.0, float(o.get("size", 180)) * 0.19)))
        _eye(pen, o, eye_x, eye_y, hr * 0.14, hr * 0.12 * eye_height, hr * (0.04 + gaze * 0.8),
             hr, line, body["lashes"], 1)
    slant = {"angry": 0.14, "sad": -0.1}.get(expression, 0.0)
    brow_lift = float(o.get("_facial_brow_raise", 0.0)) * 0.18
    brow = hair if not o.get("old") else "#B9B4AE"
    pen.chain([(eye_x - hr * 0.2, eye_y - hr * (0.29 + slant / 2 + brow_lift)),
               (eye_x + hr * 0.18, eye_y - hr * (0.29 - slant / 2 + brow_lift))],
              (hr * 0.08, hr * 0.05), brow, brow, edge=0.0)
    pen.ellipse(*at(0.46, 0.34), hr * 0.13, hr * 0.07, fill=_blush(skin))
    pen.stroke([at(1.02, 0.34), at(0.93, 0.37), at(0.87, 0.33)], _shade(skin, 0.72), hr * 0.03)
    mouth_pen = _Pen(pen.d, pen.ox + (hx + hr * 0.74) * pen.k, pen.oy, pen.k)
    _mouth(mouth_pen, o, t, expression, hr * 0.7, head_cy + hr * 0.56, line)
    if o.get("glasses"):
        pen.d.rounded_rectangle(pen.box(eye_x - hr * 0.24, eye_y - hr * 0.21, eye_x + hr * 0.22, eye_y + hr * 0.21),
                                radius=pen.w(hr * 0.12), outline="#3A3A44", width=pen.w(hr * 0.045))
        pen.line([(eye_x - hr * 0.24, eye_y - hr * 0.03), (ear_x, ear_y - hr * 0.1)], "#3A3A44", hr * 0.045)

    if o.get("ghomta"):
        rim = [at(*p) for p in [(0.80, -0.78), (0.30, -1.17), (-0.42, -1.05), (-0.72, -0.35), (-0.60, 0.55)]]
        pen.blob(rim + [at(-1.05, 0.75), at(-1.34, -0.2), at(-1.05, -1.02), at(-0.3, -1.34), at(0.45, -1.22)],
                 o["saree"], line)
        pen.stroke(rim, o["saree"], hr * 0.34)
        pen.stroke(rim, o["border"], hr * 0.12)
    _headwear(_Pen(pen.d, pen.ox + hx * pen.k, pen.oy, pen.k), o, hr, head_cy)
    arm(1, 1, True)
    if o.get("gamcha") and not o.get("headband"):
        _gamcha(pen, o, lean + body["shoulder_w"] * 0.45, shoulder_y, hip_y, body)


def _jaw_drop(o):
    """How far the chin drops (in head radii) for the current mouth shape."""
    viseme = o.get("_viseme_state")
    if viseme:
        return 0.13 * max(0.0, min(1.0, float(viseme.get("opening", 0.0))))
    return 0.07 * max(0.0, min(1.0, float(o.get("_audio_level", 0.0))))


def _mouth(pen, o, t, expression, hr, my, line):
    def oval(half_w, half_h, tongue=True):
        pen.ellipse(0, my, half_w, half_h, fill="#7E2036", outline=line, width=0.006)
        if tongue and half_h > hr * 0.08:
            pen.ellipse(0, my + half_h * 0.5, half_w * 0.6, half_h * 0.35, fill="#E8828C")

    def stroke(half_w, dy=0.0):
        pen.line([(-half_w, my + dy), (half_w, my + dy)], "#7A263A", hr * 0.07)

    def lips(half_w, half_h):
        """Upper lip with a cupid's bow and a fuller lower lip around the opening."""
        rose = "#B4525C"
        pen.stroke([(-half_w, my), (-half_w * 0.45, my - half_h - hr * 0.028), (0, my - half_h - hr * 0.012),
                    (half_w * 0.45, my - half_h - hr * 0.028), (half_w, my)], rose, hr * 0.038)
        pen.stroke([(-half_w * 0.9, my + half_h * 0.45), (0, my + half_h + hr * 0.035),
                    (half_w * 0.9, my + half_h * 0.45)], rose, hr * 0.055)

    viseme = o.get("_viseme_state")
    if viseme and viseme.get("viseme") == "REST":  # relaxed lips between words
        curve = {"happy": 0.07, "smile": 0.045, "sad": -0.045, "angry": -0.035}.get(expression, 0.0)
        pen.stroke([(-hr * 0.17, my - hr * curve), (0, my + hr * curve * 0.5), (hr * 0.17, my - hr * curve)],
                   "#7A263A", hr * 0.055)
        pen.stroke([(-hr * 0.09, my + hr * 0.085), (0, my + hr * 0.105), (hr * 0.09, my + hr * 0.085)],
                   "#B4525C", hr * 0.035)
        return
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
            if shape in ("wide", "tongue", "open") and h > hr * 0.045:  # upper teeth
                pen.d.rectangle(pen.box(-w * 0.55, my - h * 0.82, w * 0.55, my - h * 0.4), fill="#FFF4E6")
            lips(w, h)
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
