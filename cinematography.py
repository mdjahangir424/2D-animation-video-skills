"""Deterministic shot selection, beat classification and gaze planning.

This local planner preserves explicit author directions and keeps its output
compatible with the existing renderer shot vocabulary.
"""
from __future__ import annotations

import math

SHOT_DIRECTIONS = ("closeup", "medium", "two_shot", "over_shoulder")
SPECIAL_BEATS = ("reaction", "insert", "closing")


def classify_beat(beat, beat_index=0, beat_count=1):
    """Classify an authored or inferred beat without guessing from vague prose."""
    mods = set(beat.get("mods", ()))
    if "closing" in mods:
        return "closing"
    if "insert" in mods:
        return "insert"
    if "reaction" in mods:
        return "reaction"
    if mods.intersection({"sad", "angry", "surprised"}):
        return "reaction"
    text = str(beat.get("text", "")).strip().lower()
    closing_cues = ("শেষে", "সবাই বাড়ি ফিরল", "দিনের শেষে", "the end", "finally")
    if any(cue in text for cue in closing_cues):
        return "closing"
    return "dialogue" if beat.get("speaker") else "establishing"


def choose_shot(beat, beat_index=0, beat_count=1):
    """Select renderer-supported framing for a classified beat."""
    speaker = beat.get("speaker")
    mods = set(beat.get("mods", ()))
    explicit = next((name for name in SHOT_DIRECTIONS if name in mods), None)
    if explicit:
        return explicit
    kind = classify_beat(beat, beat_index, beat_count)
    if kind == "closing" or not speaker:
        return "wide"
    if kind in ("reaction", "insert"):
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
    """Find the nearest different speaker, preferring next line then previous."""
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


def safe_frame_contains(center_x, center_y, half_width, half_height,
                        frame_width, frame_height, margin=0.05):
    """Check whether a subject box fits inside a normalized safe frame."""
    values = (center_x, center_y, half_width, half_height,
              frame_width, frame_height, margin)
    if not all(math.isfinite(float(value)) for value in values):
        raise ValueError("safe-frame values must be finite")
    if frame_width <= 0 or frame_height <= 0 or half_width < 0 or half_height < 0:
        raise ValueError("frame dimensions must be positive and subject extents non-negative")
    if not 0 <= margin < 0.5:
        raise ValueError("margin must be between 0 and 0.5")
    left, right = frame_width * margin, frame_width * (1 - margin)
    top, bottom = frame_height * margin, frame_height * (1 - margin)
    return (center_x - half_width >= left and center_x + half_width <= right
            and center_y - half_height >= top and center_y + half_height <= bottom)
