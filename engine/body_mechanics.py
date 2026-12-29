"""Procedural body mechanics for balanced, continuous 2D character motion.

This module supplies deterministic gait counterbalance and action-driven body
controls. It is a stylised animation aid, not a physics or motion-capture solver.
"""
from __future__ import annotations

import math

BODY_LIMITS = {
    "body_lean": (-0.2, 0.2),
    "body_balance": (-1.0, 1.0),
    "stride_scale": (0.5, 1.5),
}


def _clamp(value, low, high):
    return max(low, min(high, value))


def _smooth(value):
    value = _clamp(value, 0.0, 1.0)
    return value * value * (3.0 - 2.0 * value)


def validate_body_state(state):
    """Reject non-finite or out-of-range body mechanics values."""
    for key, (low, high) in BODY_LIMITS.items():
        if key not in state:
            continue
        try:
            value = float(state[key])
        except (TypeError, ValueError):
            raise ValueError(f"{key} must be numeric") from None
        if not math.isfinite(value) or not low <= value <= high:
            raise ValueError(f"{key} must be between {low} and {high}")


def resolve_body_mechanics(obj, t, walking=False, running=False, gait=0.0):
    """Return stable body lean, counterbalance, stride scale and lateral sway.

    Timed action channels blend from the current value over each action's
    `blend` interval. A walking/running gait contributes subtle defaults.
    """
    lean = (0.055 if running else 0.012 if walking else 0.0)
    balance = (-gait * (0.22 if running else 0.13)) if walking else 0.0
    stride_scale = 1.0
    values = {"body_lean": lean, "body_balance": balance, "stride_scale": stride_scale}
    for key in BODY_LIMITS:
        if key in obj:
            values[key] = float(obj[key])
    for action in sorted(obj.get("actions", []), key=lambda item: float(item.get("at", 0))):
        at = float(action.get("at", 0))
        if t < at:
            break
        targets = {key: float(action[key]) for key in BODY_LIMITS if key in action}
        if not targets:
            continue
        blend = max(0.0, float(action.get("blend", 0.3)))
        progress = 1.0 if blend == 0 else _smooth((t - at) / blend)
        for key, target in targets.items():
            values[key] += (target - values[key]) * progress
    # Stable per-character phase offsets prevent a cast from breathing or swaying
    # in unison while keeping renders reproducible across machines and runs.
    identity = str(obj.get("character_id") or obj.get("name") or obj.get("id") or "default")
    phase_seed = (sum((index + 1) * ord(char) for index, char in enumerate(identity)) % 997) / 997.0 * math.tau
    phase = float(t) * (12.9 if running else 8.4 if walking else 1.25) + phase_seed
    if walking:
        torso_sway = -gait * (0.018 if running else 0.012)
    else:
        torso_sway = math.sin(phase) * 0.0035
    head_lag = _clamp(-torso_sway * 0.42 + math.sin(float(t) * 0.83 + phase_seed) * 0.0015, -0.012, 0.012)
    breath = math.sin(float(t) * 2.05 + phase_seed) * (0.0022 if walking else 0.0035)
    return {
        "lean": _clamp(values["body_lean"], *BODY_LIMITS["body_lean"]),
        "counterbalance": _clamp(values["body_balance"], *BODY_LIMITS["body_balance"]),
        "stride_scale": _clamp(values["stride_scale"], *BODY_LIMITS["stride_scale"]),
        "lateral_sway": math.sin(float(t) * (12.9 if running else 8.4)) * (0.006 if walking else 0.0015),
        "torso_sway": _clamp(torso_sway, -0.025, 0.025),
        "head_lag": head_lag,
        "breath": breath,
    }


def sample_motion_continuity(obj, times):
    """Sample body controls and flag abrupt changes between adjacent samples."""
    ordered = sorted(float(t) for t in times)
    samples = []
    previous = None
    warnings = []
    for moment in ordered:
        state = resolve_body_mechanics(
            obj, moment, bool(obj.get("walk")), obj.get("gait") == "run",
            math.sin(moment * float(obj.get("run_speed" if obj.get("gait") == "run" else "walk_speed", 8.0)))
            if obj.get("walk") else 0.0,
        )
        samples.append({"time": round(moment, 4), **state})
        if previous is not None:
            delta = abs(state["lean"] - previous["lean"])
            if delta > 0.08:
                warnings.append({
                    "time": round(moment, 4),
                    "change": round(delta, 4),
                    "message": "Body lean changes sharply between samples; review transition timing.",
                })
        previous = state
    return {"samples": samples, "warnings": warnings}
