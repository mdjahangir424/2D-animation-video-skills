"""Joint-angle arm animation shared by the renderer and limb diagnostics.

Poses are authored as hand targets, but movement between them happens in joint
space: the hand travels on an arc, the shoulder leads, the elbow follows and
settles with a small overshoot, and the wrist trails behind oscillations.
Angles use an outward frame: 0 hangs down, +pi/2 points away from the body.
"""
from __future__ import annotations

import math

import anatomy
from gait import speech_level


def _wrap(angle):
    return (angle + math.pi) % math.tau - math.pi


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


def _angles(preset, elbow_offset, hand_offset):
    """(upper-arm angle, elbow bend) of an authored pose, independent of side."""
    s, e, h = anatomy.arm(preset, (0.0, 0.0), elbow_offset, hand_offset)
    upper = math.atan2(e[0] - s[0], e[1] - s[1])
    lower = math.atan2(h[0] - e[0], h[1] - e[1])
    return upper, _wrap(lower - upper)


def _pose_angles(preset, poses, pose, index, t):
    elbow, hand = poses.get(pose, poses["swing"])[index]
    ex, ey, hx, hy = elbow[0], elbow[1], hand[0], hand[1]
    if pose == "clap":
        hx += (0.5 + 0.5 * math.sin(t * 14)) * 0.05
    upper, bend = _angles(preset, (ex, ey), (hx, hy))
    wrist = 0.0
    if pose == "wave" and index == 1:
        upper += 0.025 * math.sin(t * 8)
        bend += 0.34 * math.sin(t * 8)
        wrist = 0.38 * math.sin(t * 8 - 1.0)
    elif pose == "cheer":
        upper += 0.07 * math.sin(t * 10)
        bend += 0.14 * math.sin(t * 10 - 0.7)
        wrist = 0.18 * math.sin(t * 10 - 1.4)
    elif pose == "explain":
        upper += 0.05 * math.sin(t * 3.4 + index * 2.1)
        bend += 0.16 * math.sin(t * 3.4 + index * 2.1 - 0.6)
        wrist = 0.22 * math.sin(t * 3.4 + index * 2.1 - 1.2)
    elif pose == "shrug":
        wrist = 0.25
    elif pose in ("swing", "idle"):
        wrist = -0.08
    return upper, bend, wrist


def arm_joints(obj, poses, t, previous, pose, index, shoulder, side, *,
               side_view=False, walking=False, running=False, phase=0.0, stride_scale=1.0):
    """Return (shoulder, elbow, hand, wrist_angle) in character units."""
    preset = obj.get("preset", "boy")
    body = anatomy.body(preset)
    upper_len, fore_len = body["upper_arm"], body["forearm"]
    progress = blend_progress(obj, t)
    first = _pose_angles(preset, poses, previous, index, t)
    second = _pose_angles(preset, poses, pose, index, t)
    # Shoulder leads, elbow and wrist follow. Angles are blended without wrapping
    # so a joint never takes the impossible way round through a full fold.
    mixes = (_reach(progress / 0.9), _reach((progress - 0.06) / 0.9), _reach((progress - 0.14) / 0.86))
    upper, bend, wrist = (a + (b - a) * m for a, b, m in zip(first, second, mixes))

    way = 1 if index else -1
    if pose in ("swing", "idle"):
        if walking:
            swing = -math.sin(phase) * way * stride_scale
            trail = -math.sin(phase - 0.7) * way * stride_scale
            if side_view:
                upper = swing * (0.75 if running else 0.38) - 0.04
                bend = (1.35 + 0.3 * trail) if running else (0.22 + 0.24 * max(0.0, trail))
            else:
                # Seen from the front the swing is mostly towards the viewer.
                upper += swing * (0.10 if running else 0.05)
                bend += (0.45 if running else 0.16) * max(0.0, trail) * (-1 if running else 1)
            wrist = 0.14 * trail
        else:
            breath = math.sin(t * 2.2 + index * 0.9)
            upper += 0.012 * breath
            bend += 0.02 * math.sin(t * 2.2 + index * 0.9 - 0.8)
            if side_view:
                upper, bend = -0.03 + 0.012 * breath, 0.16
            # Talking people gesture: mostly one hand, the other joins in lightly.
            talk = speech_level(obj, t) * (1.0 if index == 1 else 0.3)
            beat = math.sin(t * 4.6 + index) + 0.5 * math.sin(t * 7.1)
            upper += talk * (0.14 + 0.05 * math.sin(t * 2.3))
            bend += talk * ((1.15 if side_view else 0.85) + 0.22 * beat)
            wrist += talk * 0.25 * math.sin(t * 4.6 + index - 1.0)

    # The shoulder girdle rises when the arm is lifted.
    lift = max(0.0, 0.35 - math.cos(upper)) / 1.35
    shoulder = (shoulder[0] + side * 0.006 * lift, shoulder[1] - 0.022 * lift)
    elbow = (shoulder[0] + side * math.sin(upper) * upper_len, shoulder[1] + math.cos(upper) * upper_len)
    hand = (elbow[0] + side * math.sin(upper + bend) * fore_len,
            elbow[1] + math.cos(upper + bend) * fore_len)
    return shoulder, elbow, hand, side * wrist
