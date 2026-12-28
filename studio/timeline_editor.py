"""Multi-track timeline model with safe clip editing and audio controls."""
from __future__ import annotations

import copy
import math
import subprocess

import sfx

TRACK_ORDER = ("Video", "Character", "Dialogue", "Voice", "Music", "SFX")
EDITABLE_KINDS = {"caption", "sound"}


def _number(value, fallback=0.0):
    try:
        number = float(value)
        return number if math.isfinite(number) else float(fallback)
    except (TypeError, ValueError):
        return float(fallback)


def build_tracks(config: dict) -> dict:
    """Return ordered multi-track clip descriptors on absolute project seconds."""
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


def _locate(config: dict, clip_id: str):
    clip = next((item for item in build_tracks(config)["clips"] if item["id"] == clip_id), None)
    if clip is None:
        raise ValueError("Timeline clip was not found.")
    if clip["kind"] not in EDITABLE_KINDS:
        raise ValueError("This track is locked; only dialogue and SFX clips can be edited.")
    return clip


def _scene_bounds(config: dict, scene_index: int):
    scene_start = sum(_number(item.get("duration")) for item in config["scenes"][:scene_index])
    return scene_start, _number(config["scenes"][scene_index].get("duration"))


def edit_clip(config: dict, clip_id: str, start: float, end: float) -> dict:
    """Move/trim a dialogue or SFX clip using absolute project seconds."""
    start, end = _number(start, float("nan")), _number(end, float("nan"))
    if not math.isfinite(start) or not math.isfinite(end) or start < 0 or end <= start:
        raise ValueError("Clip end must be greater than its non-negative start.")
    clip = _locate(config, clip_id)
    scene_index = clip["scene"] - 1
    scene_start, scene_duration = _scene_bounds(config, scene_index)
    local_start, local_end = start - scene_start, end - scene_start
    if local_start < 0 or local_end > scene_duration:
        raise ValueError("Clip must stay inside its original scene.")
    result = copy.deepcopy(config)
    target = result["scenes"][scene_index]
    if clip["kind"] == "caption":
        item = target["captions"][clip["item_index"]]
        item["start"], item["end"] = round(local_start, 3), round(local_end, 3)
    else:
        item = target["sounds"][clip["item_index"]]
        item["at"], item["duration"] = round(local_start, 3), round(local_end - local_start, 3)
    return result


def split_clip(config: dict, clip_id: str, at: float) -> dict:
    """Split a dialogue/SFX clip at an absolute project-time position."""
    clip = _locate(config, clip_id)
    at = _number(at, float("nan"))
    if not math.isfinite(at) or not clip["start"] < at < clip["end"]:
        raise ValueError("Split point must be strictly inside the selected clip.")
    result = copy.deepcopy(config)
    target = result["scenes"][clip["scene"] - 1]
    source = target["captions" if clip["kind"] == "caption" else "sounds"][clip["item_index"]]
    scene_start, _ = _scene_bounds(config, clip["scene"] - 1)
    local_at = round(at - scene_start, 3)
    second = copy.deepcopy(source)
    if clip["kind"] == "caption":
        source["end"] = local_at
        second["start"] = local_at
    else:
        original_end = _number(source.get("at")) + _number(source.get("duration"), clip["duration"])
        source["duration"] = round(local_at - _number(source.get("at")), 3)
        second["at"] = local_at
        second["duration"] = round(original_end - local_at, 3)
    target["captions" if clip["kind"] == "caption" else "sounds"].insert(clip["item_index"] + 1, second)
    return result


def delete_clip(config: dict, clip_id: str) -> dict:
    """Delete an editable dialogue or SFX clip."""
    clip = _locate(config, clip_id)
    result = copy.deepcopy(config)
    target = result["scenes"][clip["scene"] - 1]
    key = "captions" if clip["kind"] == "caption" else "sounds"
    del target[key][clip["item_index"]]
    return result


def duplicate_clip(config: dict, clip_id: str, start: float | None = None) -> dict:
    """Duplicate a clip; by default place the copy immediately after the original."""
    clip = _locate(config, clip_id)
    new_start = clip["end"] if start is None else _number(start, float("nan"))
    if not math.isfinite(new_start):
        raise ValueError("Duplicate start must be a finite number.")
    return _insert_duplicate(config, clip, new_start)


def _insert_duplicate(config: dict, clip: dict, new_start: float) -> dict:
    scene_index = clip["scene"] - 1
    scene_start, scene_duration = _scene_bounds(config, scene_index)
    local_start = new_start - scene_start
    local_end = local_start + clip["duration"]
    if local_start < 0 or local_end > scene_duration:
        raise ValueError("Duplicate must stay inside its original scene.")
    result = copy.deepcopy(config)
    target = result["scenes"][scene_index]
    key = "captions" if clip["kind"] == "caption" else "sounds"
    source = target[key][clip["item_index"]]
    duplicate = copy.deepcopy(source)
    if clip["kind"] == "caption":
        duplicate["start"], duplicate["end"] = round(local_start, 3), round(local_end, 3)
    else:
        duplicate["at"], duplicate["duration"] = round(local_start, 3), round(clip["duration"], 3)
    target[key].insert(clip["item_index"] + 1, duplicate)
    return result


def set_track_volume(config: dict, track: str, volume: float) -> dict:
    """Set Voice or Music gain as a linear multiplier in the renderer config."""
    if track not in ("Voice", "Music"):
        raise ValueError("Only Voice and Music tracks have project-level gain controls.")
    volume = _number(volume, float("nan"))
    if not math.isfinite(volume) or not 0.0 <= volume <= 2.0:
        raise ValueError("Track volume must be between 0.0 and 2.0.")
    result = copy.deepcopy(config)
    result["voice_volume" if track == "Voice" else "music_volume"] = round(volume, 3)
    return result


def waveform_samples(path: str, sample_count: int = 160) -> list[float]:
    """Decode a media file to a compact normalized RMS waveform for display."""
    if not 8 <= int(sample_count) <= 1000:
        raise ValueError("Waveform sample_count must be between 8 and 1000.")
    result = subprocess.run(
        ["ffmpeg", "-v", "error", "-i", str(path), "-f", "s16le", "-ac", "1",
         "-ar", "8000", "-"],
        capture_output=True, check=True,
    )
    import array
    samples = array.array("h")
    samples.frombytes(result.stdout[:len(result.stdout) - len(result.stdout) % 2])
    if not samples:
        return []
    if __import__("sys").byteorder != "little":
        samples.byteswap()
    bucket_size = max(1, math.ceil(len(samples) / sample_count))
    peaks = []
    for offset in range(0, len(samples), bucket_size):
        chunk = samples[offset:offset + bucket_size]
        rms = math.sqrt(sum(value * value for value in chunk) / len(chunk))
        peaks.append(round(min(1.0, rms / 32768.0), 4))
    return peaks[:sample_count]
