"""Deterministic dialogue delivery markup for voice synthesis.

Script authors may use:
  [[pause:short]] / [[pause:long]]
  [[emphasis]]important words[[/emphasis]]

Markers are converted to provider-neutral delivery text first. Provider-specific
rendering is deliberately conservative and never claims measured acoustic timing.
"""
from __future__ import annotations

import re

_MARKER = re.compile(r"\\[\\[pause:(short|long)\\]\\]|\\[\\[emphasis\\]\\]|\\[\\[/emphasis\\]\\]", re.I)
_EMPHASIS = re.compile(r"\\[\\[emphasis\\]\\](.*?)\\[\\[/emphasis\\]\\]", re.I | re.S)


def validate_delivery_text(text: str) -> list[str]:
    """Return markup issues without changing the original script text."""
    issues = []
    if not isinstance(text, str):
        return ["delivery text must be a string"]
    if text.count("[[emphasis]]") != text.count("[[/emphasis]]"):
        issues.append("emphasis markers must be paired")
    if re.search(r"\\[\\[pause:(?!short\\]|long\\])[^]]*\\]\\]", text, re.I):
        issues.append("pause must be short or long")
    return issues


def elevenlabs_delivery_text(text: str, model_id: str) -> str:
    """Convert author markers to Eleven v3 audio tags; preserve text for other models."""
    if "eleven_v3" not in str(model_id).casefold():
        return _EMPHASIS.sub(r"\\1", _MARKER.sub("", text))
    value = text.replace("[[pause:short]]", "[short pause]").replace(
        "[[pause:long]]", "[long pause]"
    )
    value = _EMPHASIS.sub(r"[strong emphasis]\\1[/strong emphasis]", value)
    return value.replace("[[/emphasis]]", "").replace("[[emphasis]]", "")


def edge_delivery_text(text: str) -> str:
    """Approximate markup for Edge-TTS using punctuation; no fake timing claim."""
    value = re.sub(r"\\[\\[pause:short\\]\\]", ", ", text, flags=re.I)
    value = re.sub(r"\\[\\[pause:long\\]\\]", ". ", value, flags=re.I)
    return _EMPHASIS.sub(lambda m: m.group(1).upper(), value)
