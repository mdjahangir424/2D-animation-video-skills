"""Map visual acting emotions to conservative speech-delivery cues."""
from __future__ import annotations

# Eleven v3 audio tags; neutral intentionally adds no tag.
ELEVENLABS_TAGS = {
    "happy": "[excited]", "angry": "[angry]", "sad": "[sad]",
    "surprised": "[surprised]", "smile": "[happy]", "neutral": "",
}

# Edge-TTS prosody is a fallback approximation, not expressive voice cloning.
EDGE_PROSODY = {
    "happy": ("+8%", "+2Hz"), "angry": ("+12%", "+5Hz"),
    "sad": ("-12%", "-4Hz"), "surprised": ("+10%", "+6Hz"),
    "smile": ("+4%", "+1Hz"), "neutral": ("+0%", "+0Hz"),
}


def normalize_emotion(emotion: str | None) -> str:
    """Normalize compiler expression labels to supported voice emotions."""
    value = str(emotion or "neutral").strip().casefold()
    return value if value in ELEVENLABS_TAGS else "neutral"


def elevenlabs_text(text: str, emotion: str | None, model_id: str) -> str:
    """Add an emotion tag only for Eleven v3; preserve literal text otherwise."""
    tag = ELEVENLABS_TAGS[normalize_emotion(emotion)]
    if not tag or "eleven_v3" not in str(model_id).casefold():
        return text
    return f"{tag} {text}"


def edge_prosody(emotion: str | None) -> tuple[str, str]:
    """Return deterministic rate and pitch adjustments for Edge-TTS."""
    return EDGE_PROSODY[normalize_emotion(emotion)]
