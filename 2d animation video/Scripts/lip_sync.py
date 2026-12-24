"""Phoneme-to-viseme timing helpers for deterministic, language-aware lip sync.

Timeline entries are scene-relative dictionaries: {start, end, phoneme}.
A Bengali grapheme is not assumed to equal a phoneme; provide phoneme timings
from a trusted aligner or reviewed annotation.
"""
from __future__ import annotations

# Broad visual classes. These are articulatory approximations, not one shape
# per Bengali letter. Bengali phonemes are represented in IPA/ASCII labels.
VISeme_BY_PHONEME = {
    # Bilabials and labiodentals: lips close or touch teeth.
    "p": "MBP", "b": "MBP", "m": "MBP", "pʰ": "MBP", "bʱ": "MBP",
    "f": "FV", "v": "FV", "ɸ": "FV",
    # Rounded vowels and labial-velar approximants.
    "u": "U", "uː": "U", "o": "O", "oː": "O", "ɔ": "O",
    "w": "U", "ʊ": "U",
    # Open and mid-front vowels.
    "a": "AA", "aː": "AA", "ɑ": "AA", "æ": "AA",
    "e": "E", "eː": "E", "ɛ": "E", "ɪ": "E", "i": "EE", "iː": "EE",
    # Tongue-visible consonant classes and neutral consonants.
    "t": "L", "d": "L", "n": "L", "l": "L", "ɾ": "L", "r": "L",
    "ʈ": "L", "ɖ": "L", "ɳ": "L", "s": "SS", "ʃ": "SS", "z": "SS",
    "tʃ": "CH", "dʒ": "CH", "k": "REST", "g": "REST", "ŋ": "REST",
    "h": "REST", "j": "EE", "ɲ": "REST", "θ": "FV", "ð": "L",
    " ": "REST", "sil": "REST", "sp": "REST",
}

VISEME_OPENING = {
    "REST": 0.0, "MBP": 0.02, "FV": 0.10, "L": 0.16,
    "SS": 0.12, "CH": 0.22, "EE": 0.28, "E": 0.36,
    "O": 0.48, "U": 0.30, "AA": 1.0,
}


def phoneme_to_viseme(phoneme: str) -> str:
    """Map a phoneme label to a coarse mouth pose; unknown labels rest safely."""
    key = str(phoneme).strip().lower()
    return VISeme_BY_PHONEME.get(key, "REST")


def viseme_at(t: float, timeline: list[dict], blend: float = 0.025) -> dict:
    """Return the active viseme and normalized opening at scene-relative time t.

    A short blend window softens boundaries without shifting the annotated
    phoneme timing. Timeline entries must have start <= end.
    """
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
    # Smooth only the visual onset/release; keep the centre pose stable.
    start, end = float(active["start"]), float(active["end"])
    if blend > 0:
        ramp_in = min(1.0, max(0.0, (t - start) / blend))
        ramp_out = min(1.0, max(0.0, (end - t) / blend))
        opening *= min(ramp_in, ramp_out)
    return {"viseme": viseme, "opening": opening}
