"""Optional spoken Bangla voices for dialogue scripts, through the edge-tts package.

edge-tts is an unofficial client for Microsoft Edge's online read-aloud voices: it needs
the internet, the text of every line is sent to Microsoft, and the service may change.
"""
from __future__ import annotations

import asyncio
from pathlib import Path

FEMALE, MALE = "bn-BD-NabanitaNeural", "bn-BD-PradeepNeural"
# There are only two Bangladeshi voices, so pitch and speed tell the characters apart.
VOICES = {
    None: (FEMALE, "+0Hz", "-5%"),  # narrator
    "girl": (FEMALE, "+28Hz", "+0%"),
    "woman": (FEMALE, "+0Hz", "+0%"),
    "boy": (MALE, "+28Hz", "+0%"),
    "man": (MALE, "+0Hz", "+0%"),
    "teacher": (MALE, "-6Hz", "-4%"),
    "elder": (MALE, "-18Hz", "-12%"),
}


class VoiceError(ValueError):
    pass


def synthesize(text: str, preset: str | None, path: Path) -> Path:
    """Write `text`, spoken as a character of type `preset` (None: narrator), to `path`."""
    try:
        import edge_tts
    except ImportError as exc:
        raise VoiceError("Voices need edge-tts: python -m pip install -r requirements-voice.txt") from exc
    voice, pitch, rate = VOICES[preset]
    try:
        asyncio.run(edge_tts.Communicate(text, voice=voice, pitch=pitch, rate=rate).save(str(path)))
    except Exception as exc:  # network and service errors come in many types
        raise VoiceError(f"Could not create the voice (is the internet connected?): {exc}") from exc
    return Path(path)
