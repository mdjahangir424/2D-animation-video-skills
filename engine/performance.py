"""Reusable character performance profiles and safe action primitives.

Profiles are deterministic defaults. Per-character values in the scene JSON always
override them, preserving backwards compatibility with existing projects.
"""
from __future__ import annotations

from copy import deepcopy

import cast

PROFILES = {
    "boy": {"blink_period": 3.5, "blink_offset": 0.25, "walk_speed": 8.6, "run_speed": 12.9, "idle_breath": 0.0045},
    "girl": {"blink_period": 3.7, "blink_offset": 0.55, "walk_speed": 8.2, "run_speed": 12.3, "idle_breath": 0.0042},
    "man": {"blink_period": 3.9, "blink_offset": 0.35, "walk_speed": 7.8, "run_speed": 11.7, "idle_breath": 0.0035},
    "woman": {"blink_period": 3.8, "blink_offset": 0.65, "walk_speed": 7.9, "run_speed": 11.8, "idle_breath": 0.0038},
    "elder": {"blink_period": 4.5, "blink_offset": 0.45, "walk_speed": 6.8, "run_speed": 10.2, "idle_breath": 0.0026},
    "teacher": {"blink_period": 4.0, "blink_offset": 0.5, "walk_speed": 7.4, "run_speed": 11.1, "idle_breath": 0.0032},
    "farmer": {"blink_period": 4.1, "blink_offset": 0.3, "walk_speed": 7.6, "run_speed": 11.4, "idle_breath": 0.0036},
    "fisherman": {"blink_period": 4.3, "blink_offset": 0.6, "walk_speed": 7.5, "run_speed": 11.3, "idle_breath": 0.0034},
    "bou": {"blink_period": 3.6, "blink_offset": 0.4, "walk_speed": 7.7, "run_speed": 11.4, "idle_breath": 0.0037},
    "dadi": {"blink_period": 4.7, "blink_offset": 0.5, "walk_speed": 6.2, "run_speed": 9.4, "idle_breath": 0.0028},
    "rakhal": {"blink_period": 3.3, "blink_offset": 0.2, "walk_speed": 8.8, "run_speed": 13.0, "idle_breath": 0.0046},
    "kishori": {"blink_period": 3.4, "blink_offset": 0.6, "walk_speed": 8.4, "run_speed": 12.6, "idle_breath": 0.0043},
}

for _index, (_key, _base) in enumerate(cast.BASES.items()):  # same gait as the base, own blink timing
    PROFILES[_key] = dict(PROFILES[_base], blink_offset=round(0.2 + (_index * 0.17) % 0.6, 2))

# Small, composable acting beats understood by the existing character timeline.
PRIMITIVES = {
    "greeting": ({"arm_pose": "wave", "expression": "smile", "blend": 0.24},
                 {"head_nod": 0.045, "at_offset": 0.18, "duration": 0.38}),
    "celebrate": ({"arm_pose": "cheer", "expression": "happy", "blend": 0.2},
                  {"jump": 0.12, "at_offset": 0.08, "duration": 0.52}),
    "reassure": ({"arm_pose": "explain", "expression": "smile", "blend": 0.3},
                 {"head_nod": 0.035, "at_offset": 0.22, "duration": 0.42}),
    "thinking": ({"arm_pose": "think", "expression": "neutral", "blend": 0.28},
                 {"look": -0.035, "at_offset": 0.12, "blend": 0.2}),
    "surprise": ({"arm_pose": "shrug", "expression": "surprised", "blend": 0.16},
                 {"blink": True, "at_offset": 0.12, "duration": 0.14}),
    "walk_start": ({"walk": True, "gait": "walk"}, {"arm_pose": "swing", "at_offset": 0.05, "blend": 0.2}),
    "walk_stop": ({"walk": False}, {"arm_pose": "idle", "at_offset": 0.05, "blend": 0.25}),
    "run_start": ({"walk": True, "gait": "run"}, {"arm_pose": "swing", "at_offset": 0.04, "blend": 0.16}),
    "run_stop": ({"walk": False, "gait": "walk"}, {"arm_pose": "idle", "at_offset": 0.06, "blend": 0.24}),
    "turn_left": ({"view": "side", "facing": -1}, {"look": -0.035, "at_offset": 0.14, "blend": 0.18}),
    "turn_right": ({"view": "side", "facing": 1}, {"look": 0.035, "at_offset": 0.14, "blend": 0.18}),
    "wave": ({"arm_pose": "wave", "expression": "smile", "blend": 0.2}, {"head_nod": 0.025, "at_offset": 0.18, "duration": 0.32}),
    "point": ({"arm_pose": "point", "expression": "neutral", "blend": 0.18}, {"look": 0.04, "at_offset": 0.12, "blend": 0.2}),
    "clap": ({"arm_pose": "clap", "expression": "happy", "blend": 0.18}, {"head_nod": 0.025, "at_offset": 0.16, "duration": 0.3}),
    "happy_reaction": ({"expression": "happy", "arm_pose": "cheer", "blend": 0.16}, {"jump": 0.08, "at_offset": 0.08, "duration": 0.42}),
    "sad_reaction": ({"expression": "sad", "arm_pose": "shrug", "blend": 0.24}, {"look": -0.025, "at_offset": 0.1, "blend": 0.28}),
    "hold_book": ({"hold": "book", "arm_pose": "explain", "blend": 0.2}, {"expression": "smile", "at_offset": 0.08}),
    "release_item": ({"hold": None}, {"arm_pose": "idle", "at_offset": 0.08, "blend": 0.2}),
}


def resolve_profile(preset: str, overrides=None) -> dict:
    """Return a fresh performance profile; explicit character settings take priority."""
    result = deepcopy(PROFILES.get(preset, PROFILES["boy"]))
    if overrides is not None:
        if not isinstance(overrides, dict):
            raise TypeError("performance profile overrides must be an object")
        allowed = set(result)
        unknown = set(overrides) - allowed
        if unknown:
            raise ValueError(f"unsupported performance profile keys: {', '.join(sorted(unknown))}")
        for key, value in overrides.items():
            if not isinstance(value, (int, float)) or isinstance(value, bool):
                raise ValueError(f"performance profile '{key}' must be numeric")
            if key in ("blink_period", "walk_speed", "run_speed") and value <= 0:
                raise ValueError(f"performance profile '{key}' must be greater than zero")
            if key == "idle_breath" and not 0 <= value <= 0.02:
                raise ValueError("performance profile 'idle_breath' must be between 0 and 0.02")
            result[key] = float(value)
    return result


def expand_primitive(name: str, at: float) -> list[dict]:
    """Expand a named acting beat into the renderer's existing action timeline."""
    if name not in PRIMITIVES:
        raise ValueError(f"unknown action primitive: {name}")
    primary, secondary = PRIMITIVES[name]
    first = {"at": float(at), **deepcopy(primary)}
    follow = {key: value for key, value in secondary.items() if key != "at_offset"}
    follow["at"] = float(at) + float(secondary.get("at_offset", 0))
    return [first, follow]
