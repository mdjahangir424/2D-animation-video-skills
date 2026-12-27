"""Advanced timeline state, viewport and history operations."""
from __future__ import annotations
import copy
import math
import timeline_editor


def apply_clip_gesture(config: dict, clip_id: str, start: float, end: float) -> dict:
    """Apply a drag or edge-resize gesture to an editable clip."""
    return timeline_editor.edit_clip(config, clip_id, start, end)


def set_track_state(state: dict, track: str, *, locked=None, muted=None) -> dict:
    if track not in timeline_editor.TRACK_ORDER:
        raise ValueError("Unknown timeline track.")
    result = copy.deepcopy(state)
    current = result.setdefault(track, {"locked": track not in ("Dialogue", "SFX"), "muted": False})
    if locked is not None:
        current["locked"] = bool(locked)
    if muted is not None:
        current["muted"] = bool(muted)
    return result


def zoom_viewport(viewport: dict, factor: float, duration: float) -> dict:
    factor = float(factor)
    if not math.isfinite(factor) or factor <= 0 or duration <= 0:
        raise ValueError("Invalid timeline zoom.")
    result = copy.deepcopy(viewport)
    result["pixels_per_second"] = min(240.0, max(12.0, float(result.get("pixels_per_second", 48.0)) * factor))
    result["scroll_x"] = max(0.0, min(float(result.get("scroll_x", 0.0)), duration * result["pixels_per_second"]))
    return result


def history_push(history: dict, config: dict, limit: int = 100) -> dict:
    result = copy.deepcopy(history)
    past = list(result.get("past", []))
    past.append(copy.deepcopy(config))
    result["past"] = past[-limit:]
    result["future"] = []
    return result


def history_undo(history: dict, current: dict):
    result = copy.deepcopy(history)
    past = list(result.get("past", []))
    if not past:
        return copy.deepcopy(current), result
    previous = past.pop()
    future = list(result.get("future", []))
    future.append(copy.deepcopy(current))
    result.update(past=past, future=future[-100:])
    return previous, result


def history_redo(history: dict, current: dict):
    result = copy.deepcopy(history)
    future = list(result.get("future", []))
    if not future:
        return copy.deepcopy(current), result
    following = future.pop()
    past = list(result.get("past", []))
    past.append(copy.deepcopy(current))
    result.update(past=past[-100:], future=future)
    return following, result
