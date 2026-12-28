"""Deterministic two-character interaction planning for scripted 2D scenes.

The planner emits renderer-compatible arm poses and gaze cues plus explicit
interaction metadata. It does not simulate physical contact or prop dynamics.
"""
from __future__ import annotations

import math

KINDS = ("handshake", "greeting", "handover", "high_five", "reassurance")

_CUES = {
    "handshake": (("explain", "happy"), ("explain", "happy")),
    "greeting": (("wave", "smile"), ("wave", "smile")),
    "handover": (("explain", "neutral"), ("point", "happy")),
    "high_five": (("cheer", "happy"), ("cheer", "happy")),
    "reassurance": (("explain", "smile"), ("shrug", "sad")),
}

_PHRASES = {
    "handshake": ("হাত মেলাল", "হ্যান্ডশেক", "করমর্দন", "shook hands", "handshake"),
    "greeting": ("সালাম দিল", "শুভেচ্ছা জানাল", "হাত নাড়ল", "hello", "greeted", "waved"),
    "handover": ("হাতে দিল", "দিয়ে দিল", "বাড়িয়ে দিল", "হস্তান্তর", "handed", "gave to", "passed to"),
    "high_five": ("হাই ফাইভ", "তালি মেলাল", "high five", "high-five"),
    "reassurance": ("সান্ত্বনা দিল", "আশ্বস্ত করল", "কাঁধে হাত", "comforted", "reassured"),
}


def infer_interaction(text: str) -> str | None:
    """Infer only explicit high-confidence interaction phrases."""
    folded = " ".join(str(text).casefold().split())
    for kind in KINDS:
        if any(phrase.casefold() in folded for phrase in _PHRASES[kind]):
            return kind
    return None


def plan_interaction(kind: str, initiator: str, partner: str, at: float,
                     duration: float = 0.8, initiator_x: float = 0.0,
                     partner_x: float = 1.0) -> dict:
    """Build a validated, symmetric interaction event and actor cues."""
    if kind not in KINDS:
        raise ValueError(f"kind must be one of {', '.join(KINDS)}")
    if not isinstance(initiator, str) or not initiator.strip():
        raise ValueError("initiator must be a non-empty character ID")
    if not isinstance(partner, str) or not partner.strip() or partner == initiator:
        raise ValueError("partner must be a different non-empty character ID")
    values = (at, duration, initiator_x, partner_x)
    if not all(math.isfinite(float(value)) for value in values):
        raise ValueError("timing and stage positions must be finite")
    if at < 0 or duration <= 0 or duration > 10:
        raise ValueError("at must be non-negative and duration must be in (0, 10]")
    if initiator_x == partner_x:
        raise ValueError("interaction participants must occupy different stage positions")

    left, right = _CUES[kind]
    return {
        "type": kind,
        "participants": [initiator, partner],
        "start": round(float(at), 3),
        "end": round(float(at + duration), 3),
        "contact": kind in ("handshake", "handover", "high_five"),
        "actions": {
            initiator: {"at": round(float(at), 3), "arm_pose": left[0],
                        "expression": left[1], "look": 32 if partner_x > initiator_x else -32},
            partner: {"at": round(float(at), 3), "arm_pose": right[0],
                      "expression": right[1], "look": 32 if initiator_x > partner_x else -32},
        },
    }
