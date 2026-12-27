"""Deterministic listener reactions to emotionally marked dialogue.

This is a conservative lexical/procedural layer. It does not claim to infer
complex human intent or emotion from audio, images, or scene semantics.
"""
from __future__ import annotations

import math

REACTION_PROFILES = {
    "sad": {"name": "empathetic", "expression": "sad", "arm_pose": "explain"},
    "angry": {"name": "cautious", "expression": "concerned", "arm_pose": "shrug"},
    "surprised": {"name": "startled", "expression": "surprised", "arm_pose": "shrug"},
    "happy": {"name": "shared_joy", "expression": "happy", "arm_pose": "cheer"},
}
SUPPORTED_EMOTIONS = tuple(REACTION_PROFILES)


def plan_character_reaction(listener, speaker, emotion, at, duration=1.2,
                            listener_x=None, speaker_x=None):
    """Plan a restrained, renderer-supported reaction for one silent listener."""
    if not isinstance(listener, str) or not listener.strip():
        raise ValueError("listener must be a non-empty character ID")
    if not isinstance(speaker, str) or not speaker.strip() or listener == speaker:
        raise ValueError("speaker must be a different non-empty character ID")
    if emotion not in REACTION_PROFILES:
        raise ValueError(f"unsupported emotion: {emotion}")
    try:
        start, span = float(at), float(duration)
        lx, sx = float(listener_x), float(speaker_x)
    except (TypeError, ValueError):
        raise ValueError("timing and stage positions must be numeric") from None
    if not all(math.isfinite(value) for value in (start, span, lx, sx)):
        raise ValueError("timing and stage positions must be finite")
    if start < 0 or not 0.5 <= span <= 10:
        raise ValueError("at must be non-negative and duration between 0.5 and 10 seconds")

    profile = REACTION_PROFILES[emotion]
    look = 28 if sx > lx else -28 if sx < lx else 0
    onset = round(start + min(0.12, span * 0.15), 3)
    finish = round(start + span, 3)
    return {
        "type": "character_emotional_reaction",
        "speaker": speaker,
        "listener": listener,
        "emotion": emotion,
        "profile": profile["name"],
        "start": round(start, 3),
        "end": finish,
        "actions": {
            listener: [
                {"at": onset, "expression": profile["expression"],
                 "arm_pose": profile["arm_pose"], "look": look, "blend": 0.25},
                {"at": finish, "expression": "neutral", "arm_pose": "swing",
                 "look": look, "blend": 0.3},
            ]
        },
    }
