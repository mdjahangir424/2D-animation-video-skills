"""Deterministic cross-scene continuity diagnostics for compiled stories."""
from __future__ import annotations

from math import isclose


_CHARACTER_FIELDS = ("preset", "x", "y", "size", "facing")
_ENVIRONMENT_FIELDS = ("environment", "time", "weather")


def audit_story_continuity(scenes):
    """Report recurring-character drift and describe explicit scene transitions.

    The audit is diagnostic only: it never mutates scene or character data.
    """
    if not isinstance(scenes, list):
        raise ValueError("scenes must be a list")

    first_seen = {}
    appearances = {}
    warnings = []
    for scene_index, scene in enumerate(scenes):
        if not isinstance(scene, dict):
            raise ValueError(f"scene {scene_index} must be an object")
        objects = scene.get("objects", [])
        if not isinstance(objects, list):
            raise ValueError(f"scene {scene_index} objects must be a list")
        current = set()
        for obj in objects:
            if not isinstance(obj, dict) or obj.get("type") != "person":
                continue
            character_id = obj.get("character_id") or obj.get("name")
            if not isinstance(character_id, str) or not character_id.strip():
                continue
            current.add(character_id)
            appearances.setdefault(character_id, []).append(scene_index)
            if character_id not in first_seen:
                first_seen[character_id] = (scene_index, obj)
                continue
            baseline_scene, baseline = first_seen[character_id]
            changed = []
            for field in _CHARACTER_FIELDS:
                before, after = baseline.get(field), obj.get(field)
                if field in ("x", "y", "size") and isinstance(before, (int, float)) and isinstance(after, (int, float)):
                    same = isclose(float(before), float(after), rel_tol=1e-4, abs_tol=1e-3)
                else:
                    same = before == after
                if not same:
                    changed.append({"field": field, "expected": before, "actual": after})
            if changed:
                warnings.append({
                    "character_id": character_id,
                    "baseline_scene": baseline_scene + 1,
                    "scene": scene_index + 1,
                    "changes": changed,
                })

    character_checks = [
        {
            "character_id": character_id,
            "scenes": [index + 1 for index in indices],
            "status": "drift" if any(w["character_id"] == character_id for w in warnings) else "stable",
        }
        for character_id, indices in appearances.items() if len(indices) > 1
    ]

    environment_transitions = []
    for index in range(1, len(scenes)):
        previous, current = scenes[index - 1], scenes[index]
        changes = {
            field: {"from": previous.get(field), "to": current.get(field)}
            for field in _ENVIRONMENT_FIELDS
            if previous.get(field) != current.get(field)
        }
        if changes:
            environment_transitions.append({
                "from_scene": index,
                "to_scene": index + 1,
                "changes": changes,
                "transition": current.get("transition", {}),
                "classification": "explicit_scene_transition",
            })

    return {
        "character_checks": character_checks,
        "environment_transitions": environment_transitions,
        "warnings": warnings,
        "status": "warnings" if warnings else "clear",
    }
