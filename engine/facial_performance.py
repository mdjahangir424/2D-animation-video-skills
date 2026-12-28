"""Deterministic, smoothly blended facial performance channels.

Values are normalized controls for eye openness, brow lift and squint.
They complement expression labels; they are not inferred from audio or video.
"""
from __future__ import annotations

import math

CHANNELS = {
    "eye_open": (0.25, 1.6),
    "brow_raise": (-0.5, 0.5),
    "squint": (0.0, 1.0),
}

EXPRESSION_PROFILE = {
    "smile": {"eye_open": 0.95, "brow_raise": 0.05, "squint": 0.05},
    "happy": {"eye_open": 0.9, "brow_raise": 0.08, "squint": 0.12},
    "neutral": {"eye_open": 1.0, "brow_raise": 0.0, "squint": 0.0},
    "sad": {"eye_open": 0.82, "brow_raise": 0.22, "squint": 0.1},
    "angry": {"eye_open": 0.78, "brow_raise": -0.22, "squint": 0.38},
    "surprised": {"eye_open": 1.35, "brow_raise": 0.42, "squint": 0.0},
}


def _smooth(value: float) -> float:
    value = max(0.0, min(1.0, value))
    return value * value * (3.0 - 2.0 * value)


def resolve_facial_state(obj: dict, t: float) -> dict[str, float]:
    """Resolve facial channels at time t with per-action smooth transitions."""
    expression = obj.get("expression", "smile")
    current = dict(EXPRESSION_PROFILE.get(expression, EXPRESSION_PROFILE["neutral"]))
    for key, bounds in CHANNELS.items():
        if key in obj:
            current[key] = float(obj[key])
            current[key] = min(bounds[1], max(bounds[0], current[key]))

    for action in sorted(obj.get("actions", []), key=lambda item: float(item.get("at", 0))):
        at = float(action.get("at", 0))
        if t < at:
            break
        target = dict(current)
        next_expression = action.get("expression")
        if next_expression:
            target.update(EXPRESSION_PROFILE.get(next_expression, {}))
        for key, bounds in CHANNELS.items():
            if key in action:
                target[key] = float(action[key])
        blend = max(0.0, float(action.get("blend", 0.35)))
        progress = 1.0 if blend == 0 else _smooth((t - at) / blend)
        current = {key: current[key] + (target[key] - current[key]) * progress for key in CHANNELS}
    return current


def validate_facial_state(state: dict) -> None:
    """Raise ValueError for non-finite or out-of-range facial controls."""
    for key, (minimum, maximum) in CHANNELS.items():
        if key not in state:
            continue
        try:
            value = float(state[key])
        except (TypeError, ValueError):
            raise ValueError(f"{key} must be numeric") from None
        if not math.isfinite(value) or not minimum <= value <= maximum:
            raise ValueError(f"{key} must be between {minimum} and {maximum}")
