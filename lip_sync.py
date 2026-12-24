"""Phoneme-to-viseme timing helpers for deterministic, language-aware lip sync.

Timeline entries are scene-relative dictionaries: {start, end, phoneme}.
A Bengali grapheme is not assumed to equal a phoneme; provide phoneme timings
from a trusted aligner or reviewed annotation.
"""
from __future__ import annotations

import unicodedata

# Broad visual classes. These are articulatory approximations, not one shape
# per Bengali letter. Bengali phonemes are represented in IPA/ASCII labels.
VISEME_BY_PHONEME = {
    "p": "MBP", "b": "MBP", "m": "MBP", "pʰ": "MBP", "bʱ": "MBP",
    "f": "FV", "v": "FV", "ɸ": "FV", "β": "FV",
    "u": "U", "uː": "U", "ʊ": "U", "ɯ": "U", "w": "U",
    "o": "O", "oː": "O", "ɔ": "O", "ɒ": "O", "ɵ": "O",
    "a": "AA", "aː": "AA", "ɑ": "AA", "æ": "AA", "ɐ": "AA",
    "e": "E", "eː": "E", "ɛ": "E", "ɪ": "E", "ɜ": "E",
    "i": "EE", "iː": "EE", "ɨ": "EE", "j": "EE",
    "t": "L", "d": "L", "n": "L", "l": "L", "ɾ": "L", "r": "L",
    "ʈ": "L", "ɖ": "L", "ɳ": "L", "ɽ": "L", "ɹ": "L",
    "s": "SS", "ʃ": "SS", "z": "SS", "ʒ": "SS", "ɕ": "SS",
    "tʃ": "CH", "dʒ": "CH", "c": "CH", "ɟ": "CH", "k": "REST", "g": "REST", "ɡ": "REST",
    "ŋ": "REST", "h": "REST", "ɲ": "REST", "θ": "FV", "ð": "L",
    " ": "REST", "sil": "REST", "sp": "REST",
}

VISEME_OPENING = {
    "REST": 0.0, "MBP": 0.02, "FV": 0.10, "L": 0.16,
    "SS": 0.12, "CH": 0.22, "EE": 0.28, "E": 0.36,
    "O": 0.48, "U": 0.30, "AA": 1.0,
}


def _normalize_ipa(phone: str) -> str:
    """Remove IPA tie bars/combining diacritics while retaining base symbols."""
    value = str(phone).strip().lower().replace("͡", "").replace("͜", "")
    return "".join(
        char for char in value
        if not unicodedata.combining(char) and char not in "ˈˌ"
    )


def phoneme_to_viseme(phoneme: str) -> str:
    """Map IPA phones (including common Bengali diacritics) to a mouth pose."""
    key = _normalize_ipa(phoneme)
    if key in VISEME_BY_PHONEME:
        return VISEME_BY_PHONEME[key]
    # Aspirated and length-marked phones retain their principal place/manner.
    base = key.rstrip("ʰʱːˑ")
    if base in VISEME_BY_PHONEME:
        return VISEME_BY_PHONEME[base]
    # IPA affricates may arrive with tie bars or as a single combined token.
    if "ʃ" in key or "ʒ" in key:
        return "CH" if key.startswith(("t", "d")) else "SS"
    return "REST"


def viseme_at(t: float, timeline: list[dict], blend: float = 0.025) -> dict:
    """Return the active viseme and normalized opening at scene-relative time t."""
    if not timeline:
        return {"viseme": "REST", "opening": 0.0}
    active = None
    for item in timeline:
        start, end = float(item["start"]), float(item["end"])
        if end < start:
            raise ValueError("phoneme timeline end must be >= start")
        if start <= t < end:
            active = item
            break
    if active is None:
        return {"viseme": "REST", "opening": 0.0}
    viseme = phoneme_to_viseme(active["phoneme"])
    opening = VISEME_OPENING[viseme]
    start, end = float(active["start"]), float(active["end"])
    if blend > 0:
        ramp_in = min(1.0, max(0.0, (t - start) / blend))
        ramp_out = min(1.0, max(0.0, (end - t) / blend))
        opening *= min(ramp_in, ramp_out)
    return {"viseme": viseme, "opening": opening}


# Geometry profile for the renderer. Width/height are relative to head radius;
# teeth/tongue hints are optional overlays and remain deliberately stylized.
VISEME_GEOMETRY = {
    "REST": {"width": 0.15, "height": 0.012, "shape": "line"},
    "MBP":  {"width": 0.17, "height": 0.0, "shape": "closed"},
    "FV":   {"width": 0.18, "height": 0.018, "shape": "lip_bite"},
    "L":    {"width": 0.14, "height": 0.055, "shape": "tongue"},
    "SS":   {"width": 0.22, "height": 0.028, "shape": "teeth"},
    "CH":   {"width": 0.16, "height": 0.075, "shape": "rounded"},
    "EE":   {"width": 0.22, "height": 0.065, "shape": "wide"},
    "E":    {"width": 0.20, "height": 0.095, "shape": "wide"},
    "O":    {"width": 0.15, "height": 0.19, "shape": "round"},
    "U":    {"width": 0.105, "height": 0.13, "shape": "round"},
    "AA":   {"width": 0.19, "height": 0.22, "shape": "open"},
}


def viseme_geometry(viseme: str, opening: float = 1.0) -> dict:
    """Return a safe, scaled mouth geometry profile for a viseme class."""
    key = str(viseme).upper()
    profile = VISEME_GEOMETRY.get(key, VISEME_GEOMETRY["REST"])
    scale = max(0.0, min(1.0, float(opening)))
    if key in ("MBP", "REST", "FV"):
        scale = 1.0
    return {
        "width": profile["width"],
        "height": profile["height"] * scale,
        "shape": profile["shape"],
    }
