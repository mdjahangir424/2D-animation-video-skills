"""Deterministic, character-specific micro-motion for background cast."""
from __future__ import annotations

import hashlib
import math

PROFILES = ("attentive_nod", "curious_glance", "blink_and_nod", "subtle_acknowledgement")


def _unit(value: str) -> int:
    return hashlib.sha256(value.encode("utf-8")).digest()[0]


def plan_crowd_behavior(participants, focal, at, duration=1.0, positions=None, seed=0):
    """Create varied, renderer-supported micro-actions for silent supporting cast.

    Character IDs and an explicit seed select stable profiles; no global RNG is used.
    """
    names = list(participants)
    if not names or any(not isinstance(name, str) or not name.strip() for name in names):
        raise ValueError("participants must contain non-empty character IDs")
    if len(set(names)) != len(names):
        raise ValueError("participant IDs must be unique")
    if not isinstance(focal, str) or not focal.strip() or focal in names:
        raise ValueError("focal must be a separate non-empty character ID")
    try:
        start, span = float(at), float(duration)
        seed_value = str(seed)
    except (TypeError, ValueError) as exc:
        raise ValueError("timing and seed must be valid") from exc
    if not math.isfinite(start) or start < 0 or not math.isfinite(span) or not 0.5 <= span <= 10:
        raise ValueError("at must be non-negative and duration must be between 0.5 and 10 seconds")
    positions = positions or {}
    required = [*names, focal]
    if any(name not in positions for name in required):
        raise ValueError("a stage position is required for every participant and focal character")
    xs = {name: float(positions[name]) for name in required}
    if any(not math.isfinite(value) for value in xs.values()):
        raise ValueError("stage positions must be finite")

    behaviors = {}
    for name in names:
        digest = hashlib.sha256(f"{seed_value}:{name}".encode("utf-8")).digest()
        profile = PROFILES[digest[0] % len(PROFILES)]
        jitter = (digest[1] / 255.0) * 0.12
        focal_look = 32 if xs[focal] > xs[name] else -32 if xs[focal] < xs[name] else 0
        away = max(-40, min(40, focal_look + (10 if digest[2] % 2 else -10)))
        actions = []
        def add(fraction, **cue):
            actions.append({"at": round(start + min(span * fraction, span - 0.06), 3), **cue})

        if profile == "attentive_nod":
            add(0.18 + jitter, head_nod=0.55, duration=0.48)
            add(0.58 + jitter / 2, blink=True, duration=0.15)
        elif profile == "curious_glance":
            add(0.16 + jitter, look=away, blend=0.16)
            add(0.48 + jitter / 2, look=focal_look, blend=0.22)
            add(0.70, blink=True, duration=0.15)
        elif profile == "blink_and_nod":
            add(0.12 + jitter, blink=True, duration=0.15)
            add(0.42 + jitter, head_nod=0.42, duration=0.42)
        else:
            add(0.22 + jitter, look=focal_look, blend=0.24)
            add(0.52 + jitter, head_nod=0.28, duration=0.38)
        behaviors[name] = {"profile": profile, "actions": actions}

    return {
        "type": "individual_crowd_behavior",
        "focal": focal,
        "participants": names,
        "start": round(start, 3),
        "end": round(start + span, 3),
        "seed": seed_value,
        "behaviors": behaviors,
    }
