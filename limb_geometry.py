"""Approximate articulated limb geometry matching the renderer's character rig.

Coordinates are world pixels with the same feet anchor as characters.draw_person.
The output is suitable for broad-phase collision diagnostics, not pixel-perfect
collision truth.
"""
from __future__ import annotations

import math

from characters import SIT_DROP, _arm_points, _motion, acting_at, state_at
from body_mechanics import resolve_body_mechanics


def character_limb_segments(obj, t):
    """Return named upper/lower limb segments for one character at time t."""
    size = float(obj.get("size", 180))
    x0, y0 = float(obj.get("x", 0)), float(obj.get("y", 0))
    act = acting_at(obj, t)
    motion_obj = {**obj, "walk": act["walk"], "gait": act["gait"]}
    walking, running, phase, gait, bob = _motion(motion_obj, t, act)
    mechanics = resolve_body_mechanics(obj, t, walking, running, gait)
    previous, pose, mix, _ = state_at(obj, t)
    segments = []

    def add(name, a, b, radius):
        if act["facing"] < 0:
            a, b = (-a[0], a[1]), (-b[0], b[1])
        points = ((x0 + a[0] * size * act["turn"], y0 + a[1] * size),
                  (x0 + b[0] * size * act["turn"], y0 + b[1] * size))
        segments.append({"name": name, "a": points[0], "b": points[1],
                         "radius": size * radius})

    hip_y = -0.36 + bob
    shoulder_y = -0.62 + bob

    if act["view"] == "side":
        lean = mechanics["lean"]
        for side, label in ((-1, "rear"), (1, "front")):
            swing = gait * side
            step = (0.13 if running else 0.05) * mechanics["stride_scale"]
            stride = (0.2 if running else 0.13) * mechanics["stride_scale"]
            lift = (max(0.0, math.cos(phase) * side) * step if walking else 0.0)
            lift += act["jump"] * 0.35
            foot = (swing * stride, -0.035 - lift)
            knee = (swing * stride * 0.55 + 0.025 + lift * 0.4, -0.19 - lift * 0.5)
            foot = (foot[0] + (0.17 - foot[0]) * act["sit"], foot[1])
            knee = (knee[0] + (0.17 - knee[0]) * act["sit"],
                    knee[1] + (hip_y + 0.01 - knee[1]) * act["sit"])
            add(f"{label}_leg_upper", (0, hip_y), knee, 0.035)
            add(f"{label}_leg_lower", knee, foot, 0.035)
        for index, way, label in ((0, -1, "rear"), (1, 1, "front")):
            a = _arm_points(previous, index, 1, t)
            b = _arm_points(pose, index, 1, t)
            ex, ey, hx, hy = (a[i] + (b[i] - a[i]) * mix for i in range(4))
            if pose in ("swing", "idle"):
                swing = -gait * way
                ex, hx = swing * (0.13 if running else 0.07), swing * (0.2 if running else 0.13)
                ey, hy = 0.14, 0.27
                if running:
                    hx, hy = hx + 0.09, 0.13
            shoulder = (lean, shoulder_y + 0.03)
            elbow, hand = (lean + ex, shoulder[1] + ey), (lean + hx, shoulder[1] + hy)
            add(f"{label}_arm_upper", shoulder, elbow, 0.029)
            add(f"{label}_arm_lower", elbow, hand, 0.023)
    else:
        stride, step = (0.15, 0.11) if running else (0.11, 0.05)
        stride *= mechanics["stride_scale"]
        step *= mechanics["stride_scale"]
        for side, label in ((-1, "left"), (1, "right")):
            swing = gait * side
            lift = max(0.0, __import__("math").cos(phase) * side) * step if walking else 0.0
            lift += act["jump"] * 0.35
            foot = (side * 0.065 + swing * stride, -0.035 - lift)
            knee = (side * 0.062 + swing * stride / 2 + (0.02 if walking else 0), -0.19 - lift * 0.5)
            foot = (foot[0] + (side * 0.13 - foot[0]) * act["sit"], foot[1])
            knee = (knee[0] + (side * 0.15 - knee[0]) * act["sit"],
                    knee[1] + (hip_y + 0.015 - knee[1]) * act["sit"])
            hip = (side * 0.055, hip_y)
            add(f"{label}_leg_upper", hip, knee, 0.034)
            add(f"{label}_leg_lower", knee, foot, 0.034)
        for index, side, label in ((0, -1, "left"), (1, 1, "right")):
            a = _arm_points(previous, index, side, t)
            b = _arm_points(pose, index, side, t)
            ex, ey, hx, hy = (a[i] + (b[i] - a[i]) * mix for i in range(4))
            if walking and pose == "swing":
                reach = 1.8 if running else 1.0
                ex -= gait * side * 0.035 * reach
                hx -= gait * side * 0.08 * reach
                hy -= 0.1 if running else 0.0
            shoulder = (side * 0.108, shoulder_y + 0.03)
            elbow, hand = (shoulder[0] + ex, shoulder[1] + ey), (shoulder[0] + hx, shoulder[1] + hy)
            add(f"{label}_arm_upper", shoulder, elbow, 0.029)
            add(f"{label}_arm_lower", elbow, hand, 0.023)
    return segments


def _point_segment_distance(point, a, b):
    dx, dy = b[0] - a[0], b[1] - a[1]
    length2 = dx * dx + dy * dy
    if length2 <= 1e-12:
        return ((point[0] - a[0]) ** 2 + (point[1] - a[1]) ** 2) ** 0.5
    p = max(0.0, min(1.0, ((point[0] - a[0]) * dx + (point[1] - a[1]) * dy) / length2))
    q = (a[0] + p * dx, a[1] + p * dy)
    return ((point[0] - q[0]) ** 2 + (point[1] - q[1]) ** 2) ** 0.5


def _segments_intersect(a, b, c, d):
    def orient(p, q, r):
        return (q[0] - p[0]) * (r[1] - p[1]) - (q[1] - p[1]) * (r[0] - p[0])
    def on_segment(p, q, r):
        return (min(p[0], r[0]) - 1e-9 <= q[0] <= max(p[0], r[0]) + 1e-9
                and min(p[1], r[1]) - 1e-9 <= q[1] <= max(p[1], r[1]) + 1e-9)
    o1, o2, o3, o4 = orient(a, b, c), orient(a, b, d), orient(c, d, a), orient(c, d, b)
    if ((o1 > 0 > o2 or o2 > 0 > o1) and (o3 > 0 > o4 or o4 > 0 > o3)):
        return True
    return ((abs(o1) <= 1e-9 and on_segment(a, c, b))
            or (abs(o2) <= 1e-9 and on_segment(a, d, b))
            or (abs(o3) <= 1e-9 and on_segment(c, a, d))
            or (abs(o4) <= 1e-9 and on_segment(c, b, d)))


def _segment_distance(left, right):
    a, b, c, d = left["a"], left["b"], right["a"], right["b"]
    if _segments_intersect(a, b, c, d):
        return 0.0
    return min(_point_segment_distance(a, c, d), _point_segment_distance(b, c, d),
               _point_segment_distance(c, a, b), _point_segment_distance(d, a, b))


def limb_collision_warnings(objects, t=0.0, max_findings=20):
    """Report cross-character limb-segment proximity at one representative time."""
    people = [obj for obj in objects if obj.get("type") == "person"]
    findings = []
    for index, left in enumerate(people):
        left_id = left.get("character_id", left.get("name", f"person-{index + 1}"))
        for other_index, right in enumerate(people[index + 1:], index + 2):
            right_id = right.get("character_id", right.get("name", f"person-{other_index}"))
            for a in character_limb_segments(left, t):
                for b in character_limb_segments(right, t):
                    distance = _segment_distance(a, b)
                    clearance = a["radius"] + b["radius"]
                    if distance < clearance:
                        findings.append({
                            "left": left_id, "left_limb": a["name"],
                            "right": right_id, "right_limb": b["name"],
                            "time": round(float(t), 3),
                            "estimated_penetration_px": round(clearance - distance, 1),
                            "message": "Articulated limb envelopes may intersect; inspect the rendered frame.",
                        })
    findings.sort(key=lambda item: item["estimated_penetration_px"], reverse=True)
    return findings[:max(0, int(max_findings))]
