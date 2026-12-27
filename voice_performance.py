"""Deterministic dialogue delivery markup for voice synthesis.

Authors may use [[pause:short]], [[pause:long]], and
[[emphasis]]important words[[/emphasis]] in dialogue.
"""
from __future__ import annotations

import re

_EMPHASIS = re.compile(r"\[\[emphasis\]\](.*?)\[\[/emphasis\]\]", re.I | re.S)
_PAUSE = re.compile(r"\[\[pause:(short|long)\]\]", re.I)
_ANY_MARKER = re.compile(r"\[\[(?:pause:[^\]]+|/?emphasis)\]\]", re.I)


def validate_delivery_text(text: str) -> list[str]:
    """Return markup issues without changing the original script text."""
    if not isinstance(text, str):
        return ["delivery text must be a string"]
    issues = []
    if text.count("[[emphasis]]") != text.count("[[/emphasis]]"):
        issues.append("emphasis markers must be paired")
    for match in re.finditer(r"\[\[pause:([^\]]+)\]\]", text, re.I):
        if match.group(1).casefold() not in ("short", "long"):
            issues.append("pause must be short or long")
            break
    return issues


def elevenlabs_delivery_text(text: str, model_id: str) -> str:
    """Convert author markers to Eleven v3 tags; preserve words on other models."""
    if "eleven_v3" not in str(model_id).casefold():
        value = _EMPHASIS.sub(r"\1", text)
        return _ANY_MARKER.sub("", value)
    value = _PAUSE.sub(
        lambda m: "[short pause]" if m.group(1).casefold() == "short" else "[long pause]",
        text,
    )
    return _EMPHASIS.sub(r"[strong]\1[/strong]", value)


def edge_delivery_text(text: str) -> str:
    """Approximate delivery for Edge-TTS with punctuation and phrase emphasis."""
    value = _PAUSE.sub(
        lambda m: ", " if m.group(1).casefold() == "short" else ". ",
        text,
    )
    return _EMPHASIS.sub(lambda m: m.group(1).upper(), value)
