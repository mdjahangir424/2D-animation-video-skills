"""Deterministic shot selection and conversational gaze planning.

This is a lightweight local planner: it does not use a remote model and never
overrides explicit camera directions written by the author.
"""
from __future__ import annotations

import math

SHOT_DIRECTIONS = ("closeup", "medium", "two_shot", "over_shoulder")


def choose_shot(beat):
    """Select a conservative shot type for one story beat."""
    speaker = beat.get("speaker")
    if not speaker:
        return "wide"
    mods = set(beat.get("mods", ()))
    explicit = next((name for name in SHOT_DIRECTIONS if name in mods), None)
    if explicit:
        return explicit
    if mods.intersection({"sad", "angry", "surprised"}):
        return "closeup"
    return "medium"


def gaze_offset(source_x, target_x, max_offset=32.0):
    """Return a bounded horizontal eye-look offset toward another stage position."""
    source_x, target_x, max_offset = float(source_x), float(target_x), float(max_offset)
    if not all(math.isfinite(value) for value in (source_x, target_x, max_offset)):
        raise ValueError("gaze coordinates and max_offset must be finite")
    if max_offset < 0 or max_offset > 40:
        raise ValueError("max_offset must be between 0 and 40 pixels")
    if target_x > source_x:
        return max_offset
    if target_x < source_x:
        return -max_offset
    return 0.0


def conversation_partner(speaker, beat_index, beats, people):
    """Find the nearest different speaker, preferring the next line then previous."""
    if not speaker:
        return None
    for beat in beats[beat_index + 1:]:
        candidate = beat.get("speaker")
        if candidate and candidate != speaker:
            return candidate
    for beat in reversed(beats[:beat_index]):
        candidate = beat.get("speaker")
        if candidate and candidate != speaker:
            return candidate
    return next((name for name in people if name != speaker), None)
