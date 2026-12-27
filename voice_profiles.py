"""Local registry for multiple personal ElevenLabs voice profiles.

The registry stores provider voice IDs and non-secret settings only. API keys and
recording samples are never written here. Removing a profile only removes its
local reference; it does not delete the clone from ElevenLabs.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from tts import profile_path, VoiceError


def registry_path() -> Path:
    return profile_path().with_name("profiles.json")


def _read_registry() -> dict[str, Any]:
    path = registry_path()
    if not path.exists():
        # Migrate the original single-profile format transparently.
        legacy = profile_path()
        if legacy.is_file():
            try:
                profile = json.loads(legacy.read_text(encoding="utf-8"))
                if isinstance(profile, dict) and profile.get("provider") == "elevenlabs" and profile.get("voice_id"):
                    return {"version": 1, "active_voice_id": str(profile["voice_id"]), "profiles": [profile]}
            except (OSError, json.JSONDecodeError):
                pass
        return {"version": 1, "active_voice_id": None, "profiles": []}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise VoiceError(f"Could not read voice registry {path}: {exc}") from exc
    if not isinstance(data, dict) or not isinstance(data.get("profiles"), list):
        raise VoiceError(f"Invalid voice registry: {path}")
    profiles = data["profiles"]
    if any(not isinstance(p, dict) or not p.get("voice_id") for p in profiles):
        raise VoiceError(f"Invalid voice entry in registry: {path}")
    data.setdefault("active_voice_id", None)
    return data


def _write_json(path: Path, value: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    try:
        path.chmod(0o600)
    except OSError:
        pass


def list_profiles() -> list[dict[str, Any]]:
    """Return safe local metadata for every saved profile."""
    data = _read_registry()
    active = data.get("active_voice_id")
    return [
        {
            "voice_id": str(p["voice_id"]),
            "name": str(p.get("voice_name") or "Personal voice"),
            "active": p["voice_id"] == active,
            "voice_id_hint": f"••••{str(p['voice_id'])[-4:]}",
        }
        for p in data["profiles"]
    ]


def save_profile(profile: dict[str, Any], *, activate: bool = True) -> dict[str, Any]:
    """Add/update a profile and optionally make it the active synthesis voice."""
    if not isinstance(profile, dict) or not profile.get("voice_id"):
        raise ValueError("A valid ElevenLabs voice_id is required.")
    if profile.get("provider") != "elevenlabs":
        raise ValueError("Only ElevenLabs voice profiles are supported.")
    data = _read_registry()
    entries = data["profiles"]
    voice_id = str(profile["voice_id"])
    normalized = dict(profile)
    normalized["voice_id"] = voice_id
    entries[:] = [p for p in entries if str(p.get("voice_id")) != voice_id]
    entries.append(normalized)
    if activate or not data.get("active_voice_id"):
        data["active_voice_id"] = voice_id
        _write_json(profile_path(), normalized)
    _write_json(registry_path(), data)
    return normalized


def activate_profile(voice_id: str) -> dict[str, Any]:
    data = _read_registry()
    selected = next((p for p in data["profiles"] if str(p["voice_id"]) == str(voice_id)), None)
    if selected is None:
        raise ValueError("The selected voice profile was not found.")
    data["active_voice_id"] = str(voice_id)
    _write_json(profile_path(), selected)
    _write_json(registry_path(), data)
    return selected


def remove_profile(voice_id: str | None = None) -> list[dict[str, Any]]:
    """Remove one local profile; if active, switch to another saved profile."""
    data = _read_registry()
    entries = data["profiles"]
    target = str(voice_id or data.get("active_voice_id") or "")
    if target:
        entries[:] = [p for p in entries if str(p.get("voice_id")) != target]
        assignments = list_assignments()
        cleaned = {speaker: assigned for speaker, assigned in assignments.items() if assigned != target}
        if cleaned != assignments:
            path = assignment_path()
            if cleaned:
                _write_json(path, cleaned)
            else:
                path.unlink(missing_ok=True)
    if data.get("active_voice_id") == target:
        data["active_voice_id"] = str(entries[-1]["voice_id"]) if entries else None
    if data.get("active_voice_id"):
        selected = next(p for p in entries if str(p["voice_id"]) == data["active_voice_id"])
        _write_json(profile_path(), selected)
    else:
        profile_path().unlink(missing_ok=True)
    if entries:
        _write_json(registry_path(), data)
    else:
        registry_path().unlink(missing_ok=True)
    return list_profiles()


def assignment_path() -> Path:
    """Return the private local character-to-voice assignment file."""
    return registry_path().with_name("speaker_assignments.json")


def list_assignments() -> dict[str, str]:
    """Return speaker IDs mapped to registered voice IDs."""
    path = assignment_path()
    if not path.is_file():
        return {}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise VoiceError(f"Could not read speaker voice assignments {path}: {exc}") from exc
    if not isinstance(data, dict) or any(
            not isinstance(k, str) or not k.strip() or not isinstance(v, str) or not v
            for k, v in data.items()):
        raise VoiceError(f"Invalid speaker voice assignments: {path}")
    return data


def assign_speaker(speaker_id: str, voice_id: str | None) -> dict[str, str]:
    """Assign a registered voice to a character or the reserved 'narrator' speaker."""
    if not isinstance(speaker_id, str) or not speaker_id.strip():
        raise ValueError("A non-empty speaker ID is required.")
    data = _read_registry()
    if voice_id is not None and not any(str(p["voice_id"]) == str(voice_id) for p in data["profiles"]):
        raise ValueError("The selected voice profile is not registered.")
    assignments = list_assignments()
    if voice_id is None:
        assignments.pop(speaker_id, None)
    else:
        assignments[speaker_id] = str(voice_id)
    path = assignment_path()
    if assignments:
        _write_json(path, assignments)
    else:
        path.unlink(missing_ok=True)
    return assignments


def profile_for_speaker(speaker_id: str | None) -> dict[str, Any] | None:
    """Resolve a character-specific voice, falling back to the active profile."""
    data = _read_registry()
    assignments = list_assignments()
    voice_id = assignments.get(speaker_id or "narrator") or data.get("active_voice_id")
    if not voice_id:
        return None
    profile = next((p for p in data["profiles"] if str(p["voice_id"]) == str(voice_id)), None)
    if profile is None:
        raise VoiceError(f"Assigned voice profile '{voice_id}' is no longer registered.")
    return dict(profile)
