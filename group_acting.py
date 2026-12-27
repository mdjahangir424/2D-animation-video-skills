"""Deterministic group-acting coordination for multi-character 2D scenes.

This plans synchronized per-character cues; it does not simulate crowd physics,
individual personality, or pixel-level collision/occlusion.
"""
from __future__ import annotations

import math

GROUP_KINDS = ("group_cheer", "group_surprise", "group_attention", "group_applause")

_CUES = {
    "group_cheer": ("cheer", "happy"),
    "group_surprise": ("shrug", "surprised"),
    "group_attention": ("point", "neutral"),
    "group_applause": ("clap", "happy"),
}

_PHRASES = {
    "group_cheer": ("সবাই উল্লাস করল", "সবাই আনন্দে চিৎকার", "সবাই খুশি হলো", "everyone cheered", "the group cheered"),
    "group_surprise": ("সবাই অবাক হলো", "সবাই চমকে উঠল", "everyone was surprised", "the group gasped"),
    "group_attention": ("সবাই তাকাল", "সবাই মনোযোগ দিল", "সবাই তার দিকে", "everyone looked", "the group focused"),
    "group_applause": ("সবাই হাততালি দিল", "সবাই তালি দিল", "everyone applauded", "the group clapped"),
}


def infer_group_action(text: str) -> str | None:
    """Infer only explicit collective-action phrases."""
    folded = " ".join(str(text).casefold().split())
    for kind in GROUP_KINDS:
        if any(phrase.casefold() in folded for phrase in _PHRASES[kind]):
            return kind
    return None


def plan_group_action(kind: str, participants, focal: str, at: float,
                      duration: float = 1.2, positions=None) -> dict:
    """Create staggered, coordinated cues for all distinct scene participants."""
    if kind not in GROUP_KINDS:
        raise ValueError(f"kind must be one of {', '.join(GROUP_KINDS)}")
    names = list(participants)
    if len(names) < 2 or any(not isinstance(name, str) or not name.strip() for name in names):
        raise ValueError("group action requires at least two non-empty character IDs")
    if len(set(names)) != len(names):
        raise ValueError("participant IDs must be unique")
    if focal not in names:
        raise ValueError("focal character must be a participant")
    positions = positions or {}
    if not math.isfinite(float(at)) or not math.isfinite(float(duration)) or at < 0 or not 0 < duration <= 10:
        raise ValueError("at must be non-negative and duration must be in (0, 10]")
    for name in names:
        value = float(positions.get(name, 0.0))
        if not math.isfinite(value):
            raise ValueError("stage positions must be finite")

    pose, expression = _CUES[kind]
    actions = {}
    for index, name in enumerate(names):
        delay = min(index * 0.08, duration * 0.25)
        look = 0
        if name != focal:
            look = 32 if float(positions.get(focal, 0.0)) > float(positions.get(name, 0.0)) else -32
        actions[name] = {
            "at": round(float(at + delay), 3),
            "arm_pose": pose,
            "expression": expression,
            "look": look,
            "blend": 0.22,
        }
    return {
        "type": kind,
        "participants": names,
        "focal": focal,
        "start": round(float(at), 3),
        "end": round(float(at + duration), 3),
        "actions": actions,
    }
