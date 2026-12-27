"""Deterministic reactions for silent/background cast members."""
from __future__ import annotations

import math

KINDS = ("attention", "surprise", "applause", "cheer", "concern")

# Conservative phrases only: ambiguous narration should not animate the crowd.
_PHRASES = {
    "applause": ("হাততালি", "তালি দিল", "করতালি", "applauded", "clapped"),
    "cheer": ("উল্লাস", "চিৎকার করে আনন্দ", "জয়ধ্বনি", "cheered", "celebrated"),
    "surprise": ("অবাক", "হতবাক", "চমকে", "surprised", "astonished", "shocked"),
    "concern": ("চিন্তিত", "উদ্বিগ্ন", "দুশ্চিন্তা", "worried", "concerned"),
    "attention": ("মনোযোগ", "তাকিয়ে", "শুনতে লাগল", "watched", "listened"),
}

_CUES = {
    "attention": ("swing", "neutral"),
    "surprise": ("shrug", "surprised"),
    "applause": ("clap", "happy"),
    "cheer": ("cheer", "happy"),
    "concern": ("think", "sad"),
}


def infer_background_reaction(text: str) -> str | None:
    """Infer a reaction only from an explicit, recognizable phrase."""
    value = str(text or "").casefold()
    for kind in ("applause", "cheer", "surprise", "concern", "attention"):
        if any(phrase in value for phrase in _PHRASES[kind]):
            return kind
    return None


def plan_background_reaction(kind, participants, focal, at, duration=1.0, positions=None):
    """Build staggered renderer-compatible cues for silent cast around a focal actor."""
    if kind not in KINDS:
        raise ValueError(f"unknown background reaction: {kind}")
    names = list(participants)
    if len(names) != len(set(names)) or not names:
        raise ValueError("background participants must be non-empty and unique")
    if focal in names:
        raise ValueError("the focal character cannot also be a background participant")
    if not isinstance(focal, str) or not focal.strip():
        raise ValueError("focal character must be a non-empty string")
    try:
        start, span = float(at), float(duration)
    except (TypeError, ValueError) as exc:
        raise ValueError("event timing must be numeric") from exc
    if not math.isfinite(start) or start < 0 or not math.isfinite(span) or span <= 0:
        raise ValueError("event timing must be finite and non-negative with positive duration")
    positions = positions or {}
    if any(name not in positions for name in names) or focal not in positions:
        raise ValueError("a finite stage position is required for every participant and focal character")
    xs = {name: float(positions[name]) for name in [*names, focal]}
    if any(not math.isfinite(x) for x in xs.values()):
        raise ValueError("stage positions must be finite")

    pose, expression = _CUES[kind]
    stagger = min(0.18, span / max(4, len(names) * 2))
    actions = {}
    for index, name in enumerate(names):
        delta = xs[focal] - xs[name]
        look = max(-32, min(32, round(delta / max(1.0, abs(delta)) * 32))) if delta else 0
        actions[name] = {
            "at": round(start + index * stagger, 3),
            "arm_pose": pose,
            "expression": expression,
            "look": look,
            "blend": 0.22,
        }
    return {
        "type": f"background_{kind}",
        "focal": focal,
        "participants": names,
        "start": round(start, 3),
        "end": round(start + span, 3),
        "actions": actions,
    }
