"""Joint-angle arm animation shared by the renderer and limb diagnostics.

Poses are authored as shoulder and elbow angles and movement happens in joint
space: the hand travels on an arc, the shoulder leads, the elbow follows and
settles with a small overshoot, and the wrist trails behind oscillations.
Angles use an outward frame: 0 hangs down, +pi/2 points away from the body.
"""
from __future__ import annotations

import math

import anatomy
from gait import speech_level


def _smooth(p):
    p = max(0.0, min(1.0, p))
    return p * p * (3 - 2 * p)


def _reach(p):
    """Minimum-jerk profile of a human reaching movement: soft start and stop."""
    p = max(0.0, min(1.0, p))
    return p * p * p * (10 - 15 * p + 6 * p * p)


MIN_MOVE = 0.6  # seconds; a real arm needs about this long to change pose


def blend_progress(obj, t):
    """Linear 0..1 progress of the most recent arm-pose change."""
    progress = 1.0
    for action in sorted(obj.get("actions", []), key=lambda a: float(a.get("at", 0))):
        at = float(action.get("at", 0))
        if t < at:
            break
        if "arm_pose" in action:
            blend = float(action.get("blend", 0.3))
            progress = 1.0 if blend <= 0 else min(1.0, (t - at) / max(blend, MIN_MOVE))
    return progress


# Front view, per arm: (upper-arm angle, forearm angle, upper length, forearm length).
# Angles are degrees from hanging, positive away from the body; a forearm past
# zero comes inward. A length below 1 is foreshortening: the segment is reaching
# towards the viewer, which is how a real elbow bends.
_REST = (8, 4, 1.0, 1.0)
FRONT = {
    "swing":         (_REST, _REST),
    "idle":          (_REST, _REST),
    "wave":          (_REST, (72, 168, 1.0, 1.0)),
    "hands_on_hips": ((38, -36, 1.0, 1.0), (38, -36, 1.0, 1.0)),
    "point":         (_REST, (76, 90, 0.95, 1.0)),
    "think":         (_REST, (11, -144, 0.62, 1.1)),
    "cheer":         ((122, 166, 1.0, 1.0), (122, 166, 1.0, 1.0)),
    "shrug":         ((20, 82, 1.0, 0.78), (20, 82, 1.0, 0.78)),
    "explain":       ((10, 30, 0.95, 0.72), (22, 76, 0.95, 0.82)),
    "clap":          ((13, -132, 0.95, 0.80), (13, -132, 0.95, 0.80)),
}
# Profile view: (upper-arm angle, elbow flexion). Positive is forward; an elbow
# only ever folds forward.
_SIDE_REST = (-2, 10)
SIDE = {
    "swing":         (_SIDE_REST, _SIDE_REST),
    "idle":          (_SIDE_REST, _SIDE_REST),
    "wave":          (_SIDE_REST, (78, 82)),
    "hands_on_hips": ((-34, 72), (-34, 72)),
    "point":         (_SIDE_REST, (80, 8)),
    "think":         (_SIDE_REST, (28, 120)),
    "cheer":         ((150, 24), (150, 24)),
    "shrug":         ((12, 68), (12, 68)),
    "explain":       ((14, 58), (30, 66)),
    "clap":          ((34, 76), (34, 76)),
}


def _pose_angles(poses, pose, index, t, side_view):
    """(upper angle, forearm angle, upper length, forearm length, wrist) in radians."""
    name = pose if pose in poses else "swing"
    if side_view:
        upper, flex = (math.radians(v) for v in SIDE[name][index])
        lengths = (1.0, 1.0)
    else:
        first, second, *lengths = FRONT[name][index]
        upper, flex = math.radians(first), math.radians(second - first)
    wrist = 0.0
    if name == "wave" and index == 1:  # the forearm waves from a steady elbow
        upper += 0.025 * math.sin(t * 8)
        flex += 0.30 * math.sin(t * 8)
        wrist = 0.34 * math.sin(t * 8 - 1.0)
    elif name == "cheer":
        upper += 0.07 * math.sin(t * 10)
        flex += 0.14 * math.sin(t * 10 - 0.7)
        wrist = 0.18 * math.sin(t * 10 - 1.4)
    elif name == "clap":  # both hands open and meet on the centre line
        flex += (0.5 + 0.5 * math.sin(t * 14)) * (-0.30 if side_view else 0.40)
    elif name == "explain":
        upper += 0.04 * math.sin(t * 3.4 + index * 2.1)
        flex += 0.13 * math.sin(t * 3.4 + index * 2.1 - 0.6)
        wrist = 0.22 * math.sin(t * 3.4 + index * 2.1 - 1.2)
    elif name == "shrug":
        wrist = 0.25
    elif name in ("swing", "idle"):
        wrist = -0.08
    return upper, upper + flex, lengths[0], lengths[1], wrist


def arm_joints(obj, poses, t, previous, pose, index, shoulder, side, *,
               side_view=False, walking=False, running=False, phase=0.0, stride_scale=1.0):
    """Return (shoulder, elbow, hand, wrist_angle) in character units."""
    preset = obj.get("preset", "boy")
    body = anatomy.body(preset)
    progress = blend_progress(obj, t)
    first = _pose_angles(poses, previous, index, t, side_view)
    second = _pose_angles(poses, pose, index, t, side_view)
    # Shoulder leads, elbow and wrist follow. Angles are blended without wrapping
    # so a joint never takes the impossible way round through a full fold.
    # When a hand is being raised the elbow folds first, so the arm never swings up stiff.
    raising = abs(second[1]) - abs(first[1]) > 0.8
    mixes = (_reach(progress / 0.9), _reach(progress / 0.6) if raising else _reach((progress - 0.06) / 0.9),
             _reach((progress - 0.06) / 0.9),
             _reach((progress - 0.06) / 0.9), _reach((progress - 0.14) / 0.86))
    upper, fore, upper_scale, fore_scale, wrist = (a + (b - a) * m for a, b, m in zip(first, second, mixes))
    if not side_view:
        # A hand crossing over to the body travels out in front, not flat across the belly.
        crossing = min(1.0, abs(second[1] - first[1]) / math.pi) if min(first[1], second[1]) < 0 else 0.0
        fore_scale *= 1 - 0.55 * crossing * math.sin(math.pi * mixes[1])

    way = 1 if index else -1
    if pose in ("swing", "idle"):
        if walking:
            swing = -math.sin(phase) * way * stride_scale
            trail = -math.sin(phase - 0.7) * way * stride_scale
            if side_view:
                upper = swing * (0.75 if running else 0.38) - 0.04
                fore = upper + ((1.35 + 0.3 * trail) if running else (0.22 + 0.24 * max(0.0, trail)))
            else:
                # Seen from the front the swing is mostly towards the viewer:
                # the elbow folds forward, so the forearm shortens.
                forward = max(0.0, trail)
                upper += swing * (0.07 if running else 0.03)
                fore += swing * (0.07 if running else 0.03) - (0.10 if running else 0.03) * forward
                fore_scale *= 1 - (0.34 if running else 0.14) * forward
                upper_scale *= 1 - 0.05 * forward
            wrist = 0.14 * trail
        else:
            breath = math.sin(t * 2.2 + index * 0.9)
            upper += 0.012 * breath
            fore += 0.012 * breath + 0.02 * math.sin(t * 2.2 + index * 0.9 - 0.8)
            # Talking people gesture: mostly one hand, the other joins in lightly.
            talk = speech_level(obj, t) * (1.0 if index == 1 else 0.25)
            beat = math.sin(t * 4.6 + index) + 0.5 * math.sin(t * 7.1)
            upper += talk * (0.07 + 0.03 * math.sin(t * 2.3))
            fore += talk * ((1.15 if side_view else 0.78) + 0.20 * beat)
            if not side_view:
                fore_scale *= 1 - 0.22 * talk
            wrist += talk * 0.22 * math.sin(t * 4.6 + index - 1.0)
    if side_view:  # an elbow never bends backwards or folds through itself
        fore = upper + max(0.03, min(2.5, fore - upper))

    # The shoulder girdle rises when the arm is lifted.
    lift = max(0.0, 0.35 - math.cos(upper)) / 1.35
    shoulder = (shoulder[0] + side * 0.006 * lift, shoulder[1] - 0.022 * lift)
    upper_len, fore_len = body["upper_arm"] * upper_scale, body["forearm"] * fore_scale
    elbow = (shoulder[0] + side * math.sin(upper) * upper_len, shoulder[1] + math.cos(upper) * upper_len)
    hand = (elbow[0] + side * math.sin(fore) * fore_len, elbow[1] + math.cos(fore) * fore_len)
    return shoulder, elbow, hand, side * wrist
