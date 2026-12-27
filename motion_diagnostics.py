"""Diagnostics for character motion timelines and scene continuity.

These checks are deliberately conservative: timeline errors are fatal, while
approximate visual overlaps are reported as review hints rather than rejected.
"""
from __future__ import annotations

import math

from limb_geometry import limb_collision_warnings

_IDENTITY_FIELDS = ("preset", "shirt", "pants", "hair", "skin", "hair_style", "head", "beard", "glasses")


def validate_motion_timeline(actions, duration=None):
    """Validate action timing and simultaneous state conflicts for one character."""
    if not isinstance(actions, list):
        raise TypeError("character actions must be a list")
    simultaneous = {}
    for index, action in enumerate(actions):
        if not isinstance(action, dict):
            raise TypeError(f"action {index + 1} must be an object")
        try:
            at = float(action.get("at", 0))
        except (TypeError, ValueError):
            raise ValueError(f"action {index + 1} has an invalid 'at' time") from None
        if not math.isfinite(at) or at < 0:
            raise ValueError(f"action {index + 1} time must be finite and non-negative")
        if duration is not None and at > float(duration) + 1e-6:
            raise ValueError(f"action {index + 1} starts after the scene duration")
        for key in ("blend", "duration"):
            if key in action:
                try:
                    value = float(action[key])
                except (TypeError, ValueError):
                    raise ValueError(f"action {index + 1} '{key}' must be numeric") from None
                if not math.isfinite(value) or value < 0:
                    raise ValueError(f"action {index + 1} '{key}' must be finite and non-negative")
        if "walk" in action and not isinstance(action["walk"], bool):
            raise ValueError(f"action {index + 1} walk must be boolean")
        state_keys = set(action) & {"walk", "gait", "view", "facing", "sit", "hold"}
        slot = simultaneous.setdefault(at, {})
        for key in state_keys:
            if key in slot and slot[key] != action[key]:
                raise ValueError(f"conflicting '{key}' values at {at:g} seconds")
            slot[key] = action[key]
    return True


def character_continuity_warnings(scenes):
    """Report repeated IDs whose preset or explicit wardrobe metadata changes."""
    known = {}
    warnings = []
    for scene_index, scene in enumerate(scenes):
        for obj in scene.get("objects", []):
            if obj.get("type") != "person" or not obj.get("character_id"):
                continue
            identity = str(obj["character_id"])
            current = {key: obj[key] for key in _IDENTITY_FIELDS if key in obj}
            if identity not in known:
                known[identity] = (scene_index + 1, current)
                continue
            first_scene, previous = known[identity]
            for key, value in current.items():
                if key in previous and previous[key] != value:
                    warnings.append({
                        "character_id": identity,
                        "field": key,
                        "first_scene": first_scene,
                        "scene": scene_index + 1,
                        "message": f"{identity}: {key} changes between scenes {first_scene} and {scene_index + 1}",
                    })
                else:
                    previous[key] = value
    return warnings


def approximate_pose_overlaps(objects):
    """Return conservative horizontal overlap hints for visible person silhouettes.

    This is a broad-phase check only; it does not replace pixel-level visual review.
    """
    people = [obj for obj in objects if obj.get("type") == "person"]
    findings = []
    for index, left in enumerate(people):
        lx = float(left.get("x", 0))
        lw = float(left.get("size", 180)) * 0.60
        for right in people[index + 1:]:
            rx = float(right.get("x", 0))
            rw = float(right.get("size", 180)) * 0.60
            overlap = (lw + rw) / 2 - abs(lx - rx)
            if overlap > 0:
                findings.append({
                    "left": left.get("character_id", left.get("name", f"person-{index + 1}")),
                    "right": right.get("character_id", right.get("name", "person")),
                    "estimated_overlap_px": round(overlap, 1),
                    "message": "Character silhouette envelopes may overlap; review the rendered frame.",
                })
    return findings
