"""Approximate articulated limb geometry matching the renderer's character rig.

Coordinates are world pixels with the same feet anchor as characters.draw_person.
The output is suitable for broad-phase collision diagnostics, not pixel-perfect
collision truth.
"""
from __future__ import annotations

import math

import anatomy
from characters import _arm_points, _motion, acting_at, state_at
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

    preset = obj.get("preset", "boy")
    body = anatomy.body(preset)
    shoulder_y = body["shoulder"] + bob + mechanics["breath"] * 0.55
    sit = act["sit"]

    def add_arm(label, joints):
        add(f"{label}_arm_upper", joints[0], joints[1], 0.029)
        add(f"{label}_arm_lower", joints[1], joints[2], 0.023)

    def add_leg(label, joints):
        add(f"{label}_leg_upper", joints[0], joints[1], 0.036)
        add(f"{label}_leg_lower", joints[1], joints[2], 0.030)

    if act["view"] == "side":
        lean = mechanics["lean"] + mechanics["torso_sway"]
        stride, step = (0.2, 0.13) if running else (0.13, 0.05)
        stride *= mechanics["stride_scale"]
        step *= mechanics["stride_scale"]
        for side, label in ((-1, "rear"), (1, "front")):
            lift = max(0.0, math.cos(phase) * side) * step if walking else 0.0
            lift += act["jump"] * 0.35
            add_leg(label, anatomy.side_leg(preset, gait * side, stride, lift, sit, bob))
        for index, way, label in ((0, -1, "rear"), (1, 1, "front")):
            a = _arm_points(previous, index, 1, t)
            b = _arm_points(pose, index, 1, t)
            ex, ey, hx, hy = (a[i] + (b[i] - a[i]) * mix for i in range(4))
            if pose in ("swing", "idle"):
                swing = -gait * way * mechanics["stride_scale"]
                ex, hx = swing * (0.13 if running else 0.07) - 0.012, swing * (0.2 if running else 0.13)
                ex += mechanics["counterbalance"] * 0.08
                hx += mechanics["counterbalance"] * 0.12
                ey, hy = 0.155, 0.30
                if running:
                    hx, hy = hx + 0.11, 0.16
            add_arm(label, anatomy.arm(preset, (lean, shoulder_y + 0.04), (ex, ey), (hx, hy)))
    else:
        stride, step = (0.15, 0.11) if running else (0.09, 0.05)
        stride *= mechanics["stride_scale"]
        step *= mechanics["stride_scale"]
        sway = mechanics["torso_sway"]
        for side, label in ((-1, "left"), (1, "right")):
            lift = max(0.0, math.cos(phase) * side) * step if walking else 0.0
            lift += act["jump"] * 0.35
            add_leg(label, anatomy.front_leg(preset, side, gait * side, stride, lift, sit, bob, walking))
        for index, side, label in ((0, -1, "left"), (1, 1, "right")):
            a = _arm_points(previous, index, side, t)
            b = _arm_points(pose, index, side, t)
            ex, ey, hx, hy = (a[i] + (b[i] - a[i]) * mix for i in range(4))
            if walking and pose == "swing":
                reach = (1.8 if running else 1.0) * mechanics["stride_scale"]
                ex -= gait * side * 0.035 * reach
                hx -= gait * side * 0.06 * reach
                ex += mechanics["counterbalance"] * 0.08
                hx += mechanics["counterbalance"] * 0.12
                hy -= 0.1 if running else 0.0
            shoulder = (side * body["shoulder_w"] * 0.9 + sway, shoulder_y + 0.035)
            add_arm(label, anatomy.arm(preset, shoulder, (ex, ey), (hx, hy)))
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
