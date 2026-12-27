"""Synchronized, deterministic emotional acting cues for speaking characters.

Maps supported dialogue emotions to renderer-supported facial, body and gesture
controls. It does not perform emotion inference itself.
"""
from __future__ import annotations

import math

from facial_performance import EXPRESSION_PROFILE

EMOTIONAL_PROFILES = {
    "happy": {"expression": "happy", "arm_pose": "explain", "body_lean": 0.025, "head_nod": 0.12},
    "sad": {"expression": "sad", "arm_pose": "explain", "body_lean": -0.045, "head_nod": -0.08},
    "angry": {"expression": "angry", "arm_pose": "hands_on_hips", "body_lean": 0.055, "head_nod": -0.05},
    "surprised": {"expression": "surprised", "arm_pose": "shrug", "body_lean": -0.015, "head_nod": 0.08},
}


def plan_emotional_performance(character, emotion, at, duration=1.2):
    """Return onset, accent and neutral-release actions for one character."""
    if not isinstance(character, str) or not character.strip():
        raise ValueError("character must be a non-empty character ID")
    if emotion not in EMOTIONAL_PROFILES:
        raise ValueError(f"unsupported emotion: {emotion}")
    try:
        start, span = float(at), float(duration)
    except (TypeError, ValueError):
        raise ValueError("timing must be numeric") from None
    if not math.isfinite(start) or not math.isfinite(span):
        raise ValueError("timing must be finite")
    if start < 0 or not 0.5 <= span <= 10:
        raise ValueError("at must be non-negative and duration between 0.5 and 10 seconds")

    profile = EMOTIONAL_PROFILES[emotion]
    face = dict(EXPRESSION_PROFILE[profile["expression"]])
    accent_at = round(start + span * 0.42, 3)
    finish = round(start + span, 3)
    return {
        "type": "synchronized_emotional_performance",
        "character": character,
        "emotion": emotion,
        "start": round(start, 3),
        "end": finish,
        "actions": [
            {"at": round(start, 3), "expression": profile["expression"], **face,
             "body_lean": profile["body_lean"], "arm_pose": profile["arm_pose"], "blend": 0.3},
            {"at": accent_at, "head_nod": profile["head_nod"], "duration": 0.42, "blink": True},
            {"at": finish, "expression": "neutral", **EXPRESSION_PROFILE["neutral"],
             "body_lean": 0.0, "arm_pose": "swing", "blend": 0.35},
        ],
    }
