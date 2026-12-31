"""Bangla speech synthesis with optional private ElevenLabs voice profile."""
from __future__ import annotations
import asyncio
import json
import os
from pathlib import Path

import cast

FEMALE, MALE = "bn-BD-NabanitaNeural", "bn-BD-PradeepNeural"
VOICES = {
    None: (FEMALE, "+0Hz", "-5%"),
    "girl": (FEMALE, "+28Hz", "+0%"),
    "woman": (FEMALE, "+0Hz", "+0%"),
    "boy": (MALE, "+28Hz", "+0%"),
    "man": (MALE, "+0Hz", "+0%"),
    "teacher": (MALE, "-6Hz", "-4%"),
    "elder": (MALE, "-18Hz", "-12%"),
    "farmer": (MALE, "-8Hz", "+0%"),
    "fisherman": (MALE, "-12Hz", "-2%"),
    "bou": (FEMALE, "+6Hz", "+0%"),
    "dadi": (FEMALE, "-16Hz", "-12%"),
    "rakhal": (MALE, "+32Hz", "+2%"),
    "kishori": (FEMALE, "+22Hz", "+0%"),
}

# Each added character speaks like its base type, nudged in pitch so a family does not sound identical.
for _index, (_key, _base) in enumerate(cast.BASES.items()):
    _voice, _pitch, _rate = VOICES[_base]
    VOICES[_key] = (_voice, f"{int(_pitch[:-2]) + (_index % 5 - 2) * 3:+d}Hz", _rate)


class VoiceError(ValueError):
    pass

def profile_path() -> Path:
    configured = os.environ.get("ANIMATION_VOICE_PROFILE")
    return Path(configured).expanduser() if configured else Path.home() / ".2d_animation_voice" / "profile.json"

def load_profile() -> dict | None:
    path = profile_path()
    if not path.is_file():
        return None
    try:
        profile = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise VoiceError(f"Could not read voice profile {path}: {exc}") from exc
    if not isinstance(profile, dict) or profile.get("provider") != "elevenlabs" or not profile.get("voice_id"):
        raise VoiceError(f"Invalid voice profile: {path}")
    return profile

def _synthesize_elevenlabs(text: str, path: Path, profile: dict, api_key: str | None = None,
                         emotion: str | None = None) -> Path:
    api_key = api_key or os.environ.get("ELEVENLABS_API_KEY")
    if not api_key:
        raise VoiceError("Set ELEVENLABS_API_KEY to use your enrolled personal voice.")
    try:
        import requests
    except ImportError as exc:
        raise VoiceError("Personal voice needs requests: pip install -r requirements-voice.txt") from exc
    from voice_acting import elevenlabs_text
    from voice_performance import elevenlabs_delivery_text
    model_id = profile.get("model_id", "eleven_v3")
    try:
        response = requests.post(
            f"https://api.elevenlabs.io/v1/text-to-speech/{profile['voice_id']}",
            params={"output_format": "mp3_44100_128"},
            headers={"xi-api-key": api_key, "Content-Type": "application/json"},
            json={"text": elevenlabs_text(elevenlabs_delivery_text(text, model_id), emotion, model_id), "model_id": model_id,
                  "voice_settings": {"stability": float(profile.get("stability", 0.5)),
                                     "similarity_boost": float(profile.get("similarity_boost", 0.85)),
                                     "use_speaker_boost": True}},
            timeout=120,
        )
        response.raise_for_status()
        audio = response.content
        if not audio:
            raise VoiceError("ElevenLabs returned empty audio.")
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(audio)
    except VoiceError:
        raise
    except Exception as exc:
        detail = getattr(getattr(exc, "response", None), "text", "")
        raise VoiceError(f"ElevenLabs personal voice generation failed: {detail or exc}") from exc
    return path

def synthesize_with_profile(text: str, preset: str | None, path: Path,
                            profile: dict | None = None,
                            api_key: str | None = None,
                            emotion: str | None = None) -> Path:
    """Synthesize with an explicitly selected profile, or the active/default voice."""
    if profile is not None:
        if not isinstance(profile, dict) or profile.get("provider") != "elevenlabs" or not profile.get("voice_id"):
            raise VoiceError("Invalid speaker voice profile.")
        return _synthesize_elevenlabs(text, path, profile, api_key=api_key, emotion=emotion)
    return synthesize(text, preset, path, api_key=api_key, emotion=emotion)


def synthesize(text: str, preset: str | None, path: Path, api_key: str | None = None,
               emotion: str | None = None) -> Path:
    """Use the enrolled personal voice when configured; otherwise use built-in Bangla voices."""
    profile = load_profile()
    if profile:
        return _synthesize_elevenlabs(text, path, profile, api_key=api_key, emotion=emotion)
    try:
        import edge_tts
    except ImportError as exc:
        raise VoiceError("Voices need edge-tts: python -m pip install -r requirements-voice.txt") from exc
    try:
        voice, pitch, rate = VOICES[preset]
        from voice_acting import edge_prosody
        from voice_performance import edge_delivery_text
        emotion_rate, emotion_pitch = edge_prosody(emotion)
        asyncio.run(edge_tts.Communicate(
            edge_delivery_text(text), voice=voice, pitch=emotion_pitch if emotion else pitch,
            rate=emotion_rate if emotion else rate,
        ).save(str(path)))
    except Exception as exc:
        raise VoiceError(f"Could not create the voice (is the internet connected?): {exc}") from exc
    return Path(path)
