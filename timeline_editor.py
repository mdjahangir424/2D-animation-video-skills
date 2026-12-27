"""Multi-track timeline model and safe clip move/trim operations.

Timeline positions are absolute project seconds; scene-owned clip timestamps remain
relative to their scene in the renderer config.
"""
from __future__ import annotations

import copy

import sfx


TRACK_ORDER = ("Video", "Character", "Dialogue", "Voice", "Music", "SFX")


def _number(value, fallback=0.0):
    try:
        return float(value)
    except (TypeError, ValueError):
        return float(fallback)


def build_tracks(config: dict) -> dict:
    """Return ordered multi-track clip descriptors from a renderer config."""
    scenes = config.get("scenes", [])
    tracks = {name: [] for name in TRACK_ORDER}
    offset = 0.0

    def add(track, clip_id, scene_index, start, end, label, kind, item_index=None, editable=False):
        tracks[track].append({
            "id": clip_id, "track": track, "scene": scene_index + 1,
            "start": round(float(start), 3), "end": round(float(end), 3),
            "duration": round(float(end) - float(start), 3), "label": str(label)[:120],
            "kind": kind, "item_index": item_index, "editable": bool(editable),
        })

    for scene_index, scene in enumerate(scenes):
        duration = _number(scene.get("duration"))
        scene_end = offset + duration
        add("Video", f"scene:{scene_index}", scene_index, offset, scene_end,
            scene.get("environment", f"Scene {scene_index + 1}"), "scene")
        for item_index, obj in enumerate(scene.get("objects", [])):
            if isinstance(obj, dict) and obj.get("type") == "person":
                name = obj.get("name") or obj.get("character_id") or "Character"
                add("Character", f"scene:{scene_index}:character:{item_index}", scene_index,
                    offset, scene_end, name, "character")
        for item_index, caption in enumerate(scene.get("captions", [])):
            if not isinstance(caption, dict):
                continue
            start = max(0.0, _number(caption.get("start")))
            end = min(duration, _number(caption.get("end"), duration))
            if end > start:
                speaker = caption.get("speaker") or caption.get("speaker_id") or "Narration"
                add("Dialogue", f"scene:{scene_index}:caption:{item_index}", scene_index,
                    offset + start, offset + end, f"{speaker}: {caption.get('text', '')}",
                    "caption", item_index, True)
        for item_index, sound in enumerate(scene.get("sounds", [])):
            if not isinstance(sound, dict):
                continue
            start = max(0.0, _number(sound.get("at")))
            default_duration = (duration - start if sound.get("name") in sfx.AMBIENT
                                else sfx.LENGTHS.get(sound.get("name"), 3.0))
            clip_duration = max(0.0, _number(sound.get("duration"), default_duration))
            end = min(duration, start + clip_duration)
            if end > start:
                add("SFX", f"scene:{scene_index}:sound:{item_index}", scene_index,
                    offset + start, offset + end, sound.get("name", "Sound effect"),
                    "sound", item_index, True)
        offset = scene_end

    if config.get("audio"):
        add("Voice", "project:voice", 0, 0.0, offset, "Narration / dialogue audio", "voice")
    if config.get("music"):
        add("Music", "project:music", 0, 0.0, offset, "Background music file", "music")
    for track in TRACK_ORDER:
        tracks[track].sort(key=lambda clip: (clip["start"], clip["end"], clip["id"]))
    return {"duration": round(offset, 3), "tracks": tracks,
            "clips": [clip for track in TRACK_ORDER for clip in tracks[track]]}


def edit_clip(config: dict, clip_id: str, start: float, end: float) -> dict:
    """Move/trim an editable caption or SFX clip; return a validated copy."""
    try:
        start, end = float(start), float(end)
    except (TypeError, ValueError) as exc:
        raise ValueError("Clip start and end must be numbers.") from exc
    if start < 0 or end <= start:
        raise ValueError("Clip end must be greater than its non-negative start.")
    timeline = build_tracks(config)
    clip = next((item for item in timeline["clips"] if item["id"] == clip_id), None)
    if clip is None:
        raise ValueError("Timeline clip was not found.")
    if not clip["editable"]:
        raise ValueError("This track is locked; only dialogue and SFX clips can be moved or trimmed.")
    scene_index = clip["scene"] - 1
    scene_start = sum(_number(item.get("duration")) for item in config["scenes"][:scene_index])
    scene_duration = _number(config["scenes"][scene_index].get("duration"))
    local_start, local_end = start - scene_start, end - scene_start
    if local_start < 0 or local_end > scene_duration:
        raise ValueError("Clip must stay inside its original scene.")
    result = copy.deepcopy(config)
    target = result["scenes"][scene_index]
    if clip["kind"] == "caption":
        item = target["captions"][clip["item_index"]]
        item["start"], item["end"] = round(local_start, 3), round(local_end, 3)
    elif clip["kind"] == "sound":
        item = target["sounds"][clip["item_index"]]
        item["at"], item["duration"] = round(local_start, 3), round(local_end - local_start, 3)
    else:
        raise ValueError("Unsupported timeline clip type.")
    return result
