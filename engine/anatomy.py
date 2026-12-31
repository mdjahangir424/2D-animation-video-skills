"""Human skeleton shared by the renderer, limb diagnostics and lip-sync QA.

Units are character size: (0, 0) is between the feet and y is negative upward.
Bone lengths stay constant while a pose changes; elbows and side-view knees are
solved with two-bone inverse kinematics so limbs never stretch or detach.
"""
from __future__ import annotations

import math

import cast

SIT_DROP = 0.2
ANKLE_Y = -0.035

_ADULT = {"hip": -0.47, "shoulder": -0.75, "shoulder_w": 0.118, "waist_w": 0.078,
          "hip_w": 0.092, "upper_arm": 0.165, "forearm": 0.150, "reach": 1.12,
          "tunic": 0.0, "lashes": False}
_CHILD = {**_ADULT, "hip": -0.43, "shoulder": -0.69, "shoulder_w": 0.102,
          "waist_w": 0.075, "hip_w": 0.084, "upper_arm": 0.148, "forearm": 0.135, "reach": 1.02}

BODIES = {
    "boy": _CHILD,
    "girl": {**_CHILD, "tunic": 0.10, "lashes": True},
    "man": {**_ADULT, "shoulder_w": 0.128, "waist_w": 0.086},
    "woman": {**_ADULT, "shoulder_w": 0.106, "waist_w": 0.068, "hip_w": 0.098,
              "tunic": 0.16, "lashes": True},
    "elder": {**_ADULT, "hip": -0.45, "shoulder": -0.72, "tunic": 0.11},
    "teacher": {**_ADULT, "shoulder_w": 0.108, "waist_w": 0.070, "hip_w": 0.098,
                "tunic": 0.14, "lashes": True},
}
BODIES.update({
    "farmer": {**BODIES["man"], "shoulder_w": 0.130},
    "fisherman": {**BODIES["man"], "shoulder_w": 0.122, "waist_w": 0.078},
    "bou": {**BODIES["woman"], "tunic": 0.0},
    "dadi": {**BODIES["elder"], "shoulder_w": 0.104, "tunic": 0.0, "lashes": True},
    "rakhal": {**BODIES["boy"], "waist_w": 0.070},
    "kishori": {**BODIES["girl"], "tunic": 0.13},
})


BODIES.update({key: BODIES[base] for key, base in cast.BASES.items()})


def body(preset):
    return BODIES.get(preset, BODIES["boy"])


def head_center(preset, hr):
    """Head centre height for a standing character (chin sits above the neck)."""
    return body(preset)["shoulder"] - 0.04 - 1.06 * hr


def mouth_center(preset, hr):
    return head_center(preset, hr) + 0.56 * hr


def two_bone(root, target, first, second, hint):
    """Return (joint, end) for a two-bone limb, bending towards `hint`."""
    dx, dy = target[0] - root[0], target[1] - root[1]
    dist = math.hypot(dx, dy)
    if dist < 1e-9:
        dx, dy, dist = 0.0, 1.0, 1.0
    ux, uy = dx / dist, dy / dist
    reach = max(abs(first - second) + 1e-4, min(dist, (first + second) * 0.999))
    along = (first * first - second * second + reach * reach) / (2 * reach)
    off = math.sqrt(max(0.0, first * first - along * along))
    side = 1.0 if (hint[0] - root[0]) * -uy + (hint[1] - root[1]) * ux >= 0 else -1.0
    joint = (root[0] + ux * along - uy * off * side, root[1] + uy * along + ux * off * side)
    return joint, (root[0] + ux * reach, root[1] + uy * reach)


def arm(preset, shoulder, elbow_offset, hand_offset):
    """Turn authored pose offsets into an anatomically consistent arm."""
    b = body(preset)
    k = b["reach"]
    hint = (shoulder[0] + elbow_offset[0] * k, shoulder[1] + elbow_offset[1] * k)
    target = (shoulder[0] + hand_offset[0] * k, shoulder[1] + hand_offset[1] * k)
    elbow, hand = two_bone(shoulder, target, b["upper_arm"], b["forearm"], hint)
    return shoulder, elbow, hand


def front_leg(preset, side, swing, stride, lift, sit, bob, walking, shift=0.0):
    b = body(preset)
    hip = (side * b["hip_w"] * 0.55 + shift, b["hip"] + bob)
    foot = (side * 0.062 + swing * stride, ANKLE_Y - lift)
    knee = ((hip[0] + foot[0]) / 2 + side * 0.004 + (0.012 if walking else 0.0),
            (hip[1] + foot[1]) / 2 - lift * 0.25)
    # Seated, seen from the front: the thighs point at the viewer.
    foot = (foot[0] + (side * 0.11 - foot[0]) * sit, foot[1])
    knee = (knee[0] + (side * 0.12 - knee[0]) * sit, knee[1] + (hip[1] + 0.025 - knee[1]) * sit)
    return hip, knee, foot


def side_leg(preset, swing, stride, lift, sit, bob, pitch=0.0):
    b = body(preset)
    hip = (0.0, b["hip"] + bob)
    foot = (swing * stride, ANKLE_Y - lift - abs(math.sin(pitch)) * 0.035)
    bone = (ANKLE_Y - b["hip"]) / 2 * 1.015
    knee, foot = two_bone(hip, foot, bone, bone, (1.0, (hip[1] + foot[1]) / 2))
    seat_knee, seat_foot = (bone, hip[1] + 0.02), (bone, ANKLE_Y)
    knee = tuple(k + (s - k) * sit for k, s in zip(knee, seat_knee))
    foot = tuple(f + (s - f) * sit for f, s in zip(foot, seat_foot))
    return hip, knee, foot
