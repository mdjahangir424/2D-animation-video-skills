"""Mouth shapes from the words being spoken (Bangla or English), when no audio timing exists.

The text is split into mouth movements (consonant closures, vowels, pauses) and
spread over the speaking interval. It is an estimate for natural-looking talk,
not phoneme alignment; reviewed `phonemes` always take priority.
"""
from __future__ import annotations

from functools import lru_cache

from lip_sync import VISEME_OPENING

_VOWELS = {
    "অ": "O", "আ": "AA", "ই": "EE", "ঈ": "EE", "উ": "U", "ঊ": "U", "ঋ": "E", "এ": "E", "ঐ": "O", "ও": "O", "ঔ": "O",
    "া": "AA", "ি": "EE", "ী": "EE", "ু": "U", "ূ": "U", "ৃ": "E", "ে": "E", "ৈ": "O", "ো": "O", "ৌ": "O",
    "a": "AA", "e": "E", "i": "EE", "o": "O", "u": "U",
}
_LIPS = {**dict.fromkeys("পফবভমpbm", "MBP"), **dict.fromkeys("fv", "FV"), "w": "U", "ও": "O"}
_OTHER = {**dict.fromkeys("সশষজযঝsz", "SS"), **dict.fromkeys("চছj", "CH"), **dict.fromkeys("তথদধনটঠডঢণলরড়ঢ়tdnlr", "L")}
_WEIGHT = {"MBP": 0.6, "FV": 0.6, "L": 0.5, "SS": 0.6, "CH": 0.6, "REST": 1.6}


@lru_cache(maxsize=512)
def units(text):
    """[(viseme, relative length)] for a line of text."""
    out = []
    chars = str(text).lower()
    for index, ch in enumerate(chars):
        following = chars[index + 1] if index + 1 < len(chars) else " "
        if ch in _VOWELS:
            out.append((_VOWELS[ch], 1.0))
        elif ch in _LIPS or ch in _OTHER or "ক" <= ch <= "হ":
            shape = _LIPS.get(ch) or _OTHER.get(ch) or "E"
            if shape != "E":
                out.append((shape, _WEIGHT.get(shape, 0.6)))
            # A Bangla consonant with no vowel sign carries the inherent vowel.
            if "ক" <= ch <= "হ" and following not in _VOWELS and following not in "্ " and following.isalpha():
                out.append(("O", 0.8))
        elif ch in "।.,!?;:—":
            out.append(("REST", _WEIGHT["REST"]))
        elif ch == " " and out and out[-1][0] != "REST":
            out.append(("REST", 0.25))
    return tuple(out) or (("E", 1.0), ("REST", 0.5))


def viseme_from_text(t, lines):
    """Active mouth shape at time t for [[start, end, text], ...], blended between sounds."""
    for start, end, text in lines:
        if not start <= t < end:
            continue
        parts = units(text)
        total = sum(length for _, length in parts)
        at = (t - start) / (end - start) * total
        passed = 0.0
        for index, (shape, length) in enumerate(parts):
            if at <= passed + length:
                p = (at - passed) / length
                opening = 0.0 if shape == "REST" else VISEME_OPENING[shape]
                near = parts[index - 1] if p < 0.5 and index else parts[min(index + 1, len(parts) - 1)]
                other = 0.0 if near[0] == "REST" else VISEME_OPENING[near[0]]
                mix = max(0.0, abs(p - 0.5) - 0.2) / 0.6  # ease towards the neighbouring sound
                return {"viseme": shape, "opening": opening + (other - opening) * mix}
            passed += length
    return None
