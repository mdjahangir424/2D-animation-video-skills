"""Human walk and stance timing shared by the renderer and limb diagnostics."""
from __future__ import annotations

import math


SIDE_STRIDE = 0.13  # half a step, as a fraction of character size


def foot_path(phase, way):
    """(position -1..1, lift 0..1) of one foot.

    For half of each cycle the foot is planted and slides back at a constant rate
    (the body passing over it); for the other half it swings forward in an arc.
    """
    cycle = ((phase + (0.0 if way > 0 else math.pi) + math.pi / 2) % math.tau) / math.pi
    if cycle < 1.0:  # swing
        return -math.cos(math.pi * cycle), math.sin(math.pi * cycle) ** 1.2
    return 1.0 - 2.0 * (cycle - 1.0), 0.0


def travel_phase(distance, size, stride_scale=1.0):
    """Gait phase after walking `distance` pixels, so planted feet do not skate."""
    return distance / (4 * SIDE_STRIDE * stride_scale * size) * math.tau


def foot_pitch(phase, way, walking):
    """Foot rotation in radians; positive lifts the heel, negative lifts the toes.

    The foot lands on the heel, rolls flat, pushes off from the toes and swings
    through with the toes recovering for the next heel strike.
    """
    if not walking:
        return 0.0
    s, c = math.sin(phase) * way, math.cos(phase) * way
    if c > 0:  # swinging forward
        return 0.1 - 0.4 * s
    if s > 0.4:  # heel strike
        return -0.3 * (s - 0.4) / 0.6
    if s < -0.4:  # push off
        return 0.5 * (-s - 0.4) / 0.6
    return 0.0


def stance_shift(obj, t, walking, sit):
    """Sideways hip movement: walking weight transfer or slow idle shifting."""
    if sit > 0.5:
        return 0.0
    if walking:
        phase = t * float(obj.get("walk_speed", 8))
        return -0.008 * math.cos(phase)
    offset = float(obj.get("blink_offset", 0.4)) * 7
    return 0.007 * math.sin(t * 0.8 + offset) + 0.003 * math.sin(t * 1.9 + offset * 2)


def head_tilt(obj, t):
    """Small living head movement in degrees."""
    offset = float(obj.get("blink_offset", 0.4)) * 5
    return 1.6 * math.sin(t * 0.9 + offset) + 0.7 * math.sin(t * 2.3 + offset * 3)


def speech_level(obj, t, ramp=0.3):
    """0..1 envelope that eases talking gestures in and out of speaking turns."""
    level = 0.0
    for start, end in obj.get("speaking", []):
        if start <= t <= end:
            edge = max(0.0, min(1.0, (t - start) / ramp, (end - t) / ramp))
            level = max(level, edge * edge * (3 - 2 * edge))
    return level
