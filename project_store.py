"""Versioned, portable project-file format for Bangla Animation Studio."""
from __future__ import annotations

import json
import re
from typing import Any

FORMAT = "2d-animation-studio-project"
PROJECT_VERSION = 1
MAX_PROJECT_BYTES = 20 * 1024 * 1024


def validate_config(config: Any) -> dict:
    """Validate the portable scene document without touching referenced media files."""
    if not isinstance(config, dict):
        raise ValueError("Project config must be a JSON object.")
    width, height, fps = config.get("width"), config.get("height"), config.get("fps")
    if any(isinstance(v, bool) or not isinstance(v, int) for v in (width, height, fps)):
        raise ValueError("Project width, height and fps must be integers.")
    if not (64 <= width <= 7680 and 64 <= height <= 7680 and 1 <= fps <= 120):
        raise ValueError("Project dimensions or frame rate are outside supported limits.")
    scenes = config.get("scenes")
    if not isinstance(scenes, list) or not scenes:
        raise ValueError("Project must contain at least one scene.")
    if len(scenes) > 500:
        raise ValueError("Project contains too many scenes (maximum 500).")
    for index, scene in enumerate(scenes, start=1):
        if not isinstance(scene, dict):
            raise ValueError(f"Scene {index} must be an object.")
        duration = scene.get("duration")
        if isinstance(duration, bool) or not isinstance(duration, (int, float)):
            raise ValueError(f"Scene {index} duration must be a number.")
        if not 0 < duration <= 3600:
            raise ValueError(f"Scene {index} duration must be between 0 and 3600 seconds.")
    return config


def timeline_segments(config: dict) -> list[dict]:
    """Return ordered scene blocks with cumulative timeline positions in seconds."""
    validate_config(config)
    cursor = 0.0
    segments = []
    for index, scene in enumerate(config["scenes"]):
        duration = float(scene["duration"])
        captions = [str(item.get("text", "")).strip()
                    for item in scene.get("captions", []) if isinstance(item, dict)]
        label = " ".join(captions)[:72] or str(scene.get("environment", "Scene"))
        segments.append({
            "index": index,
            "start": cursor,
            "end": cursor + duration,
            "duration": duration,
            "label": label,
        })
        cursor += duration
    return segments


def safe_project_filename(name: str) -> str:
    """Return a safe download name; never use it as a filesystem path."""
    stem = re.sub(r"[^A-Za-z0-9._-]+", "_", str(name or "animation_project"))
    stem = stem.strip("._-")[:80] or "animation_project"
    return stem if stem.lower().endswith(".json") else stem + ".json"


def _safe_output_filename(name: str) -> str:
    """Normalize an output name to exactly one .mp4 extension."""
    safe = safe_project_filename(name)
    stem = safe[:-5] if safe.lower().endswith(".json") else safe
    if stem.lower().endswith(".mp4"):
        stem = stem[:-4]
    return (stem or "animation_project") + ".mp4"


def dumps(config: dict, filename: str = "animation_project.mp4") -> bytes:
    validate_config(config)
    document = {
        "format": FORMAT,
        "project_version": PROJECT_VERSION,
        "output_filename": _safe_output_filename(filename),
        "config": config,
    }
    payload = json.dumps(document, ensure_ascii=False, indent=2).encode("utf-8")
    if len(payload) > MAX_PROJECT_BYTES:
        raise ValueError("Project file is larger than the 20 MB limit.")
    return payload


def loads(payload: bytes | str) -> tuple[dict, str]:
    """Read a versioned project file and return (config, output filename)."""
    if isinstance(payload, str):
        payload = payload.encode("utf-8")
    if not isinstance(payload, bytes) or len(payload) > MAX_PROJECT_BYTES:
        raise ValueError("Project file is invalid or exceeds the 20 MB limit.")
    try:
        document = json.loads(payload.decode("utf-8-sig"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise ValueError("Project file is not valid UTF-8 JSON.") from exc
    if not isinstance(document, dict) or document.get("format") != FORMAT:
        raise ValueError("This file is not a Bangla Animation Studio project.")
    version = document.get("project_version")
    if version != PROJECT_VERSION:
        raise ValueError(f"Unsupported project version: {version!r}.")
    config = validate_config(document.get("config"))
    filename = safe_project_filename(document.get("output_filename", "animation_project.mp4"))
    if filename.lower().endswith(".json"):
        filename = filename[:-5] + ".mp4"
    return config, filename
