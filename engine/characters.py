"""Stylised 2D characters. Drawn supersampled so edges stay smooth."""
from __future__ import annotations

import math
from PIL import Image, ImageDraw

from lip_sync import viseme_geometry
from performance import resolve_profile
from facial_performance import resolve_facial_state
from body_mechanics import resolve_body_mechanics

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
VIEWS = ("front", "side")
GAITS = ("walk", "run")
HOLDABLE = ("book", "ball", "flower", "cup", "phone", "bag")
SIT_DROP = 0.17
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
    look_cfg["look"] = act["look"]
    look_cfg["walk"] = act["walk"]
    look_cfg["_blink"] = act["blink"]
    look_cfg.update({"_facial_" + key: value for key, value in resolve_facial_state(look_cfg, t).items()})
    size = float(obj.get("size", 180))
    headroom = max([float(a.get("jump", 0)) for a in obj.get("actions", [])] + [0.0])
    half_w, top, bottom = 0.6, 1.2 + headroom, 0.08
    ss = SS if size <= 600 else 2  # close-ups are large enough already
    canvas = Image.new("RGBA", (math.ceil(size * half_w * 2 * ss), math.ceil(size * (top + bottom) * ss)), (0, 0, 0, 0))
    pen = _Pen(ImageDraw.Draw(canvas), size * half_w * ss, size * top * ss, size * ss)
    shrink = 1 - min(0.5, act["jump"] * 1.5)
    pen.ellipse(0, 0, 0.22 * shrink, 0.028 * shrink, fill=(20, 30, 40, 60))
    if act["sit"] > 0.5 and look_cfg.get("seat", True):
        _stool(pen, look_cfg)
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


def _stool(pen, o):
    wood = o.get("seat_color", "#9A6A43")
    seat_y = -0.36 + SIT_DROP + 0.02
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




def _draw_shoe(pen, foot, shoe, line, side_view=False):
    """Draw a shaped shoe with a distinct heel, instep and toe rather than an oval."""
    cx, cy = foot[0] + (0.035 if side_view else 0.022), foot[1] + 0.012
    if side_view:
        outline = [
            (cx - 0.052, cy - 0.018), (cx - 0.025, cy - 0.026),
            (cx + 0.028, cy - 0.024), (cx + 0.066, cy - 0.006),
            (cx + 0.091, cy + 0.008), (cx + 0.087, cy + 0.022),
            (cx + 0.065, cy + 0.029), (cx - 0.046, cy + 0.024),
        ]
    else:
        outline = [
            (cx - 0.043, cy - 0.025), (cx - 0.024, cy - 0.034),
            (cx + 0.028, cy - 0.032), (cx + 0.057, cy - 0.021),
            (cx + 0.068, cy - 0.002), (cx + 0.058, cy + 0.019),
            (cx + 0.034, cy + 0.027), (cx - 0.035, cy + 0.023),
            (cx - 0.052, cy + 0.009),
        ]
    pen.d.polygon([pen.p(*point) for point in outline], fill=shoe, outline=line)
    # A narrow sole edge gives the shoe a grounded, three-dimensional profile.
    if side_view:
        pen.line([(cx - 0.043, cy + 0.022), (cx + 0.065, cy + 0.027),
                  (cx + 0.087, cy + 0.018)], line, 0.005, round_ends=False)
    else:
        pen.line([(cx - 0.035, cy + 0.02), (cx + 0.035, cy + 0.024),
                  (cx + 0.057, cy + 0.014)], line, 0.004, round_ends=False)


def _draw_hand(pen, wrist, elbow, skin, line, pose="idle", side_view=False):
    """Draw an articulated, readable hand aligned to the forearm direction.

    The wrist is the arm endpoint. A tapered palm, four separated fingers and
    an opposing thumb replace the old featureless circular hand marker.
    Geometry is kept in character units so it scales with the rig.
    """
    dx, dy = wrist[0] - elbow[0], wrist[1] - elbow[1]
    length = math.hypot(dx, dy)
    if length < 1e-6:
        dx, dy, length = 0.0, 1.0, 1.0
    ux, uy = dx / length, dy / length
    # Perpendicular axis; hand width is reduced in profile to show its edge.
    px, py = -uy, ux
    width_scale = 0.68 if side_view else 1.0
    palm_len, palm_half = 0.052, 0.023 * width_scale

    def point(forward, across):
        return (wrist[0] + ux * forward + px * across,
                wrist[1] + uy * forward + py * across)

    palm = [point(-0.012, -palm_half * 0.72), point(0.008, -palm_half),
            point(0.038, -palm_half * 0.78), point(palm_len, -palm_half * 0.38),
            point(palm_len, palm_half * 0.38), point(0.038, palm_half * 0.78),
            point(0.008, palm_half), point(-0.012, palm_half * 0.72)]
    pen.d.polygon([pen.p(*q) for q in palm], fill=skin)
    pen.line(palm + [palm[0]], line, 0.007, round_ends=False)

    # Fingers have staggered lengths and individual contours. A point gesture
    # extends the index finger while the remaining fingers stay curled.
    offsets = (-0.014, -0.004, 0.006, 0.015)
    lengths = (0.034, 0.044, 0.040, 0.032)
    for i, (offset, finger_len) in enumerate(zip(offsets, lengths)):
        start = point(0.041, offset * width_scale)
        if pose == "point" and i == 1:
            finger_len = 0.064
            end = point(0.041 + finger_len, offset * width_scale * 1.12)
            pen.limb([start, end], skin, 0.009 * width_scale, line)
        elif pose == "point":
            finger_len = 0.018 + (0.004 if i == 2 else 0.0)
            end = point(0.041 + finger_len, offset * width_scale * 1.12)
            pen.limb([start, end], skin, 0.009 * width_scale, line)
        elif pose == "hold":
            # The prop is centred at the wrist. Curl the fingers back toward
            # the forearm so they cross its near edge instead of extending
            # away from the object beyond the wrist.
            bend = point(0.004, offset * width_scale * 1.35)
            tip = point(-0.028, offset * width_scale * 1.55)
            pen.limb([start, bend, tip], skin, 0.009 * width_scale, line)
        else:
            end = point(0.041 + finger_len, offset * width_scale * 1.12)
            pen.limb([start, end], skin, 0.009 * width_scale, line)

    # Thumb opposes the fingers and turns inward for a supported grip.
    thumb_base = point(0.012, -palm_half * 0.72)
    thumb_mid = point(0.026 if pose != "hold" else -0.004,
                      -palm_half * (1.65 if pose != "hold" else 1.45))
    thumb_tip = point(0.046 if pose != "hold" else -0.027,
                      -palm_half * (1.48 if pose != "hold" else 0.62))
    pen.limb([thumb_base, thumb_mid, thumb_tip], skin, 0.011 * width_scale, line)


def _motion(o, t, act):
    walking = bool(o.get("walk"))
    running = walking and act["gait"] == "run"
    phase = t * float(o.get("run_speed", 12) if running else o.get("walk_speed", 8))
    gait = math.sin(phase) if walking else 0.0
    if running:
        bob = -abs(math.cos(phase)) * 0.045
    else:
        bob = -abs(math.cos(phase)) * 0.018 if walking else math.sin(t * 2.2) * float(o.get("idle_breath", 0.004))
    return walking, running, phase, gait, bob + SIT_DROP * act["sit"]


def _front_torso_outline(sway=0.0):
    """Return a symmetric front torso contour with shoulder, waist and hip shaping."""
    return [
        (sway - 0.125, -0.02), (sway - 0.145, -0.07),
        (sway - 0.132, -0.12), (sway - 0.105, -0.20),
        (sway - 0.115, -0.26), (sway - 0.140, -0.31),
        (sway + 0.140, -0.31), (sway + 0.115, -0.26),
        (sway + 0.105, -0.20), (sway + 0.132, -0.12),
        (sway + 0.145, -0.07), (sway + 0.125, -0.02),
    ]


def _draw(pen, o, t, act):
    line = o.get("outline", "#2A2630")
    skin = o.get("skin", "#F1C29B")
    shirt = o.get("shirt", o.get("color", "#2563EB"))
    pants, hair = o["pants"], o["hair"]
    shoe = o.get("shoes", "#2B2522")
    hr = float(o["head"])
    style = o["hair_style"]
    previous, pose, mix, expression = state_at(o, t)

    walking, running, phase, gait, bob = _motion(o, t, act)
    mechanics = resolve_body_mechanics(o, t, walking, running, gait)
    stride, step = (0.15, 0.11) if running else (0.11, 0.05)
    stride *= mechanics["stride_scale"]
    step *= mechanics["stride_scale"]
    sit = act["sit"]
    hip_y, shoulder_y = -0.36 + bob, -0.62 + bob
    shoulder_y += mechanics["breath"] * 0.55
    head_cy = -0.66 - hr + bob + act["head_nod"] * hr + mechanics["breath"] * 0.18

    # Legs: the swinging foot lifts off the ground.
    for side in (-1, 1):
        swing = gait * side
        lift = max(0.0, math.cos(phase) * side) * step if walking else 0.0
        lift += act["jump"] * 0.35
        foot = (side * 0.065 + swing * stride, -0.035 - lift)
        knee = (side * 0.062 + swing * stride / 2 + (0.02 if walking else 0), -0.19 - lift * 0.5)
        # Seated, seen from the front: knees come forward and apart.
        foot = (foot[0] + (side * 0.13 - foot[0]) * sit, foot[1])
        knee = (knee[0] + (side * 0.15 - knee[0]) * sit, knee[1] + (hip_y + 0.015 - knee[1]) * sit)
        pen.tapered_limb([(side * 0.055, hip_y), knee, foot], pants, line, (0.078, 0.060, 0.042), joint_radius=0.034)
        _draw_shoe(pen, foot, shoe, line)


    # Torso and neck.
    sway = mechanics["torso_sway"]
    torso_points = [pen.p(x, shoulder_y + y) for x, y in _front_torso_outline(sway)]
    pen.d.polygon(torso_points, fill=shirt)
    pen.d.line(torso_points + [torso_points[0]], fill=line, width=pen.w(0.009), joint="curve")
    pen.d.rounded_rectangle(pen.box(-0.038 + sway, shoulder_y - 0.075, 0.038 + sway, shoulder_y),
                            radius=pen.w(0.02), fill=skin)
    pen.d.polygon([pen.p(-0.05 + sway, shoulder_y - 0.02), pen.p(sway, shoulder_y + 0.045), pen.p(0.05 + sway, shoulder_y - 0.02)], fill=skin)

    # Head follows the torso with a small, delayed counter-motion.
    head_pen = _Pen(pen.d, pen.ox + mechanics["head_lag"] * pen.k, pen.oy, pen.k)
    for side in (-1, 1):
        head_pen.ellipse(side * hr * 0.98, head_cy + hr * 0.08, hr * 0.17, hr * 0.22, fill=skin, outline=line)
    # Back hair must be behind the skull/face. Drawing it after the face base
    # covered the entire cheek area for the long-hair preset.
    _hair_back(head_pen, style, hair, hr, head_cy, line, t, phase)
    head_outline = _front_head_outline()
    head_pixels = [head_pen.p(x * hr, head_cy + y * hr) for x, y in head_outline]
    head_pen.d.polygon(head_pixels, fill=skin)
    head_pen.d.line(head_pixels + [head_pixels[0]], fill=line,
                    width=head_pen.w(0.009), joint="curve")
    _hair_front(head_pen, style, hair, hr, head_cy)
    _face(head_pen, o, t, expression, hr, head_cy, line, hair)

    # Arms go last so gestures can pass in front of the face.
    for index, side in enumerate((-1, 1)):
        a = _arm_points(previous, index, side, t)
        b = _arm_points(pose, index, side, t)
        ex, ey, hx, hy = (a[i] + (b[i] - a[i]) * mix for i in range(4))
        if walking and pose == "swing":
            reach = (1.8 if running else 1.0) * mechanics["stride_scale"]
            ex -= gait * side * 0.035 * reach
            hx -= gait * side * 0.08 * reach
            ex += mechanics["counterbalance"] * 0.08
            hx += mechanics["counterbalance"] * 0.12
            hy -= 0.1 if running else 0.0
        sx, sy = side * 0.108 + sway, shoulder_y + 0.03
        elbow, hand = (sx + ex, sy + ey), (sx + hx, sy + hy)
        pen.tapered_limb([(sx, sy), elbow, hand], skin, line, (0.052, 0.039, 0.027), joint_radius=0.024)
        pen.limb([(sx, sy), ((sx + elbow[0]) / 2, (sy + elbow[1]) / 2)], shirt, 0.058, line)
        if side == 1 and act["hold"]:
            _held(pen, act["hold"], hand[0], hand[1], line)
        _draw_hand(pen, hand, elbow, skin, line, pose="hold" if side == 1 and act["hold"] else pose)
        if pose == "point" and side == 1 and mix > 0.5 and not act["hold"]:
            pen.limb([hand, (hand[0] + 0.07, hand[1] - 0.008)], skin, 0.02, line)


def _hair_back(pen, style, hair, hr, head_cy, line, t, phase):
    if style == "long":
        pen.d.rounded_rectangle(pen.box(-hr * 1.12, head_cy - hr * 0.4, hr * 1.12, head_cy + hr * 1.55),
                                radius=pen.w(hr * 0.7), fill=hair)
    elif style == "ponytail":
        sway = math.sin(t * 3 + phase * 0.2) * 0.012
        pen.ellipse(-hr * 1.15 + sway, head_cy + hr * 0.25, hr * 0.38, hr * 0.72, fill=hair)
    elif style == "bun":
        pen.ellipse(0, head_cy - hr * 1.05, hr * 0.45, hr * 0.4, fill=hair, outline=line)


def _draw_side(pen, o, t, act):
    """Profile view looking right; `facing: -1` mirrors it."""
    line = o.get("outline", "#2A2630")
    skin = o.get("skin", "#F1C29B")
    shirt = o.get("shirt", o.get("color", "#2563EB"))
    pants, hair = o["pants"], o["hair"]
    shoe = o.get("shoes", "#2B2522")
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
    hip_y, shoulder_y = -0.36 + bob, -0.62 + bob
    shoulder_y += mechanics["breath"] * 0.55
    head_cy = -0.66 - hr + bob + act["head_nod"] * hr + mechanics["breath"] * 0.18

    def leg(way):
        swing = gait * way
        lift = (max(0.0, math.cos(phase) * way) * step if walking else 0.0) + act["jump"] * 0.35
        foot = (swing * stride, -0.035 - lift)
        knee = (swing * stride * 0.55 + 0.025 + lift * 0.4, -0.19 - lift * 0.5)
        foot = (foot[0] + (0.17 - foot[0]) * sit, foot[1])
        knee = (knee[0] + (0.17 - knee[0]) * sit, knee[1] + (hip_y + 0.01 - knee[1]) * sit)
        pen.tapered_limb([(0, hip_y), knee, foot], pants, line, (0.080, 0.060, 0.043), joint_radius=0.034)
        _draw_shoe(pen, foot, shoe, line, side_view=True)

    def arm(index, way, near):
        a = _arm_points(previous, index, 1, t)
        b = _arm_points(pose, index, 1, t)
        ex, ey, hx, hy = (a[i] + (b[i] - a[i]) * mix for i in range(4))
        if pose in ("swing", "idle"):
            swing = -gait * way * mechanics["stride_scale"]
            ex, hx = swing * (0.13 if running else 0.07), swing * (0.2 if running else 0.13)
            ex += mechanics["counterbalance"] * 0.08
            hx += mechanics["counterbalance"] * 0.12
            ey, hy = 0.14, 0.27
            if running:
                hx, hy = hx + 0.09, 0.13
        sx, sy = lean, shoulder_y + 0.03
        elbow, hand = (sx + ex, sy + ey), (sx + hx, sy + hy)
        pen.tapered_limb([(sx, sy), elbow, hand], skin, line, (0.052, 0.039, 0.027), joint_radius=0.024)
        pen.limb([(sx, sy), ((sx + elbow[0]) / 2, (sy + elbow[1]) / 2)], shirt, 0.058, line)
        if near and act["hold"]:
            _held(pen, act["hold"], hand[0], hand[1], line)
        _draw_hand(pen, hand, elbow, skin, line, pose="hold" if near and act["hold"] else pose, side_view=True)

    leg(-1)
    arm(0, -1, False)
    leg(1)
    hx = lean * 1.4 + mechanics["head_lag"]
    if style == "long":
        pen.d.rounded_rectangle(pen.box(hx - hr * 1.2, head_cy - hr * 0.3, hx, head_cy + hr * 1.55),
                                radius=pen.w(hr * 0.55), fill=hair)
    elif style == "ponytail":
        sway = math.sin(t * 3 + phase * 0.2) * 0.012 - lean * 0.6
        pen.ellipse(hx - hr * 1.2 + sway, head_cy + hr * 0.2, hr * 0.4, hr * 0.7, fill=hair)
    elif style == "bun":
        pen.ellipse(hx - hr * 0.9, head_cy - hr * 0.7, hr * 0.45, hr * 0.42, fill=hair, outline=line)
    pen.d.polygon([pen.p(-0.075, shoulder_y - 0.02 + 0.03), pen.p(0.075 + lean, shoulder_y - 0.02),
                   pen.p(0.085, hip_y + 0.035), pen.p(-0.085, hip_y + 0.035)], fill=shirt, outline=line)
    pen.ellipse(lean / 2, shoulder_y + 0.025, 0.08, 0.05, fill=shirt)
    # Profile neck tapers beneath the skull and blends into the upper chest.
    neck = [(hx - 0.035, shoulder_y - 0.11), (hx + 0.028, shoulder_y - 0.11),
            (hx + 0.045, shoulder_y + 0.018), (hx + 0.075, shoulder_y + 0.045),
            (hx - 0.045, shoulder_y + 0.045), (hx - 0.028, shoulder_y + 0.018)]
    pen.d.polygon([pen.p(*point) for point in neck], fill=skin, outline=line)
    pen.line([(hx - 0.025, shoulder_y + 0.015), (hx + 0.045, shoulder_y + 0.015)],
             "#B97D68", 0.003, round_ends=False)

    # Head: nose breaks the outline, one eye and brow, ear towards the back.
    pen.ellipse(hx + hr * 0.98, head_cy + hr * 0.16, hr * 0.19, hr * 0.15, fill=skin, outline=line)
    pen.ellipse(hx, head_cy, hr, hr, fill=skin, outline=line, width=0.009)
    pen.ellipse(hx + hr * 0.89, head_cy + hr * 0.16, hr * 0.14, hr * 0.12, fill=skin)
    back = [(math.cos(math.radians(a)) * 1.05, math.sin(math.radians(a)) * 1.06) for a in range(140, 316, 10)]
    front = [(0.55, -0.68), (0.1, -0.5), (-0.15, -0.05), (-0.45, 0.45)]
    pen.d.polygon([pen.p(hx + x * hr, head_cy + y * hr) for x, y in back + front], fill=hair)
    pen.ellipse(hx - hr * 0.22, head_cy + hr * 0.12, hr * 0.17, hr * 0.22, fill=skin, outline=line)
    eye_x, eye_y = hx + hr * 0.55, head_cy - hr * 0.04
    period = float(o.get("blink_period", 3.7))
    blink = max(float(o.get("_blink", 0.0)),
                 1.0 if abs((t + float(o.get("blink_offset", 0.4))) % period - 0.12) < 0.07 else 0.0)
    if blink > 0.82 or expression == "happy":
        pen.d.arc(pen.box(eye_x - hr * 0.15, eye_y - hr * 0.1, eye_x + hr * 0.15, eye_y + hr * 0.14),
                  200, 340, fill=line, width=pen.w(hr * 0.07))
    else:
        eye_height = max(0.025, float(o.get("_facial_eye_open", 1.0)) * (1.0 - blink * 0.9) * (1.0 - 0.65 * float(o.get("_facial_squint", 0.0))))
        pen.ellipse(eye_x, eye_y, hr * 0.14, hr * 0.19 * eye_height, fill="#FFFFFF", outline=line, width=0.005)
        gaze = max(-0.07, min(0.07, float(o.get("look", 0)) / max(1.0, float(o.get("size", 180)) * 0.19)))
        pen.ellipse(eye_x + hr * (0.05 + gaze), eye_y + hr * 0.03, hr * 0.08, hr * 0.11 * eye_height, fill="#2A1E1C")
    slant = {"angry": 0.14, "sad": -0.1}.get(expression, 0.0)
    brow_lift = float(o.get("_facial_brow_raise", 0.0)) * 0.18
    pen.line([(eye_x - hr * 0.18, eye_y - hr * (0.33 + slant / 2 + brow_lift)), (eye_x + hr * 0.17, eye_y - hr * (0.33 - slant / 2 + brow_lift))],
             hair, hr * 0.075)
    pen.ellipse(hx + hr * 0.45, head_cy + hr * 0.32, hr * 0.13, hr * 0.07, fill=(236, 128, 118, 95))
    if o.get("beard"):
        pen.d.chord(pen.box(hx - hr * 0.1, head_cy, hx + hr * 0.95, head_cy + hr * 1.18), 20, 165, fill=o["beard"])
    mouth_pen = _Pen(pen.d, pen.ox + (hx + hr * 0.62) * pen.k, pen.oy, pen.k)
    _mouth(mouth_pen, o, t, expression, hr * 0.7, head_cy + hr * 0.55, line)
    if o.get("glasses"):
        pen.ellipse(eye_x, eye_y, hr * 0.23, hr * 0.24, outline="#3A3A44", width=hr * 0.05)
        pen.line([(eye_x - hr * 0.23, eye_y), (hx - hr * 0.15, eye_y)], "#3A3A44", hr * 0.05)

    arm(1, 1, True)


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


def _front_head_outline():
    """Normalized front-view skull contour with cheek width and a tapered jaw."""
    return [
        (0.0, -1.0), (0.42, -0.96), (0.74, -0.82), (0.93, -0.52),
        (1.0, -0.12), (0.94, 0.30), (0.78, 0.66), (0.52, 0.91),
        (0.28, 1.02), (0.0, 1.06), (-0.28, 1.02), (-0.52, 0.91),
        (-0.78, 0.66), (-0.94, 0.30), (-1.0, -0.12), (-0.93, -0.52),
        (-0.74, -0.82), (-0.42, -0.96),
    ]


def _face(pen, o, t, expression, hr, cy, line, hair):
    period = float(o.get("blink_period", 3.7))
    blink = max(float(o.get("_blink", 0.0)),
                 1.0 if abs((t + float(o.get("blink_offset", 0.4))) % period - 0.12) < 0.07 else 0.0)
    size = float(o.get("size", 180))
    look = max(-0.07, min(0.07, float(o.get("look", 0)) / max(1.0, size * 0.19)))
    eye_y = cy - hr * 0.02
    for side in (-1, 1):
        ex = side * hr * 0.4
        if blink > 0.82 or expression == "happy":
            pen.d.arc(pen.box(ex - hr * 0.17, eye_y - hr * 0.1, ex + hr * 0.17, eye_y + hr * 0.14),
                      200, 340, fill=line, width=pen.w(hr * 0.07))
        else:
            big = 1.18 if expression == "surprised" else 1.0
            eye_height = max(0.025, float(o.get("_facial_eye_open", 1.0)) * (1.0 - blink * 0.9) * (1.0 - 0.65 * float(o.get("_facial_squint", 0.0))))
            # Reduce the oversized eye-to-face ratio; retain readable pupils at wide shot scale.
            pen.ellipse(ex, eye_y, hr * 0.135 * big, hr * 0.155 * big * eye_height, fill="#FFFFFF", outline=line, width=0.005)
            px = ex + look * hr * 1.15
            pen.ellipse(px, eye_y + hr * 0.025, hr * 0.073, hr * 0.09 * eye_height, fill="#2A1E1C")
            pen.ellipse(px - hr * 0.023, eye_y - hr * 0.005, hr * 0.022, hr * 0.022, fill="#FFFFFF")
        inner, outer = -0.37, -0.34
        if expression == "angry":
            inner, outer = -0.22, -0.40
        elif expression == "sad":
            inner, outer = -0.40, -0.28
        elif expression == "surprised":
            inner, outer = -0.42, -0.42
        brow_lift = float(o.get("_facial_brow_raise", 0.0)) * 0.18
        pen.line([(side * hr * 0.24, cy + hr * (inner - brow_lift)), (side * hr * 0.57, cy + hr * (outer - brow_lift))], hair, hr * 0.075)
        pen.ellipse(side * hr * 0.64, cy + hr * 0.3, hr * 0.15, hr * 0.075, fill=(236, 128, 118, 95))
    # Define a subtle bridge and rounded tip; keep nostrils understated at normal scale.
    pen.line([(hr * 0.015, cy + hr * 0.10), (hr * 0.055, cy + hr * 0.235),
              (hr * 0.015, cy + hr * 0.275)], "#B97D68", hr * 0.026)
    pen.d.arc(pen.box(-hr * 0.075, cy + hr * 0.205, hr * 0.085, cy + hr * 0.315),
              12, 168, fill="#A96E5D", width=pen.w(hr * 0.025))
    pen.ellipse(-hr * 0.052, cy + hr * 0.275, hr * 0.018, hr * 0.012, fill="#A96E5D")
    pen.ellipse(hr * 0.052, cy + hr * 0.275, hr * 0.018, hr * 0.012, fill="#A96E5D")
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
