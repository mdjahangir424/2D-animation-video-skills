"""Read-only validation for canonical transcript and timed media intervals."""
from __future__ import annotations

import math
import unicodedata
from collections.abc import Mapping, Sequence


def normalize_transcript_token(value: str) -> str:
    """Normalize Unicode canonically and collapse whitespace without rewriting spelling."""
    normalized = unicodedata.normalize("NFC", str(value))
    return " ".join(normalized.split())


def _valid_span(item: Mapping) -> tuple[float, float] | None:
    try:
        start, end = float(item["start"]), float(item["end"])
    except (KeyError, TypeError, ValueError):
        return None
    if not math.isfinite(start) or not math.isfinite(end) or start < 0 or end <= start:
        return None
    return start, end


def _confidence_errors(item: Mapping, label: str) -> list[str]:
    if "confidence" not in item:
        return []
    value = item.get("confidence")
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return [f"{label} confidence must be a numeric value in [0, 1]."]
    if not math.isfinite(float(value)) or not 0 <= float(value) <= 1:
        return [f"{label} confidence must be a finite value in [0, 1]."]
    errors = []
    if not str(item.get("confidence_source", "")).strip():
        errors.append(f"{label} confidence requires confidence_source.")
    if not str(item.get("confidence_meaning", "")).strip():
        errors.append(f"{label} confidence requires confidence_meaning.")
    return errors


def validate_transcript_timeline(
    words: Sequence[dict] | None,
    phonemes: Sequence[dict] | None = None,
    media_duration_seconds: float | None = None,
) -> dict:
    """Validate word inventory linkage, optional confidence metadata and media bounds.

    Confidence values are preserved as producer-defined scores; this validator
    does not interpret them as calibrated probabilities.
    """
    errors: list[str] = []
    word_items = list(words or [])
    phone_items = list(phonemes or [])
    inventory: dict[str, dict] = {}
    valid_word_spans: list[tuple[float, float, str]] = []
    valid_phone_spans: list[tuple[float, float, str]] = []
    duration = None

    if media_duration_seconds is not None:
        try:
            duration = float(media_duration_seconds)
        except (TypeError, ValueError):
            duration = None
        if duration is None or not math.isfinite(duration) or duration <= 0:
            errors.append("media_duration_seconds must be a positive finite number.")
            duration = None

    for index, word in enumerate(word_items):
        if not isinstance(word, Mapping):
            errors.append(f"Transcript word at index {index} must be an object.")
            continue
        word_id = str(word.get("word_id", word.get("id", ""))).strip()
        token = normalize_transcript_token(word.get("word", ""))
        if not word_id:
            errors.append(f"Transcript word at index {index} has no word_id.")
        elif word_id in inventory:
            errors.append(f"Duplicate transcript word_id: {word_id}.")
        else:
            inventory[word_id] = dict(word)
        if not token:
            errors.append(f"Transcript word at index {index} has empty word text.")
        span = _valid_span(word)
        if span is None:
            errors.append(f"Transcript word {word_id or index!r} has invalid timing.")
        else:
            valid_word_spans.append((span[0], span[1], word_id))
            if duration is not None and span[1] > duration:
                errors.append(f"Transcript word {word_id or index!r} exceeds media duration.")
        errors.extend(_confidence_errors(word, f"Transcript word {word_id or index!r}"))

    for left, right in zip(valid_word_spans, valid_word_spans[1:]):
        if right[0] < left[0]:
            errors.append("Transcript word intervals are not in chronological order.")
            break

    for index, phone in enumerate(phone_items):
        if not isinstance(phone, Mapping):
            errors.append(f"Phoneme at index {index} must be an object.")
            continue
        phone_id = str(phone.get("phone_id", phone.get("id", index))).strip()
        span = _valid_span(phone)
        if span is None:
            errors.append(f"Phoneme {phone_id!r} has invalid timing.")
        else:
            valid_phone_spans.append((span[0], span[1], phone_id))
            if duration is not None and span[1] > duration:
                errors.append(f"Phoneme {phone_id!r} exceeds media duration.")
        if word_items:
            word_id = str(phone.get("word_id", "")).strip()
            if not word_id:
                errors.append(f"Phoneme {phone_id!r} has no word_id for transcript inventory validation.")
            elif word_id not in inventory:
                errors.append(f"Phoneme {phone_id!r} references unknown transcript word_id {word_id!r}.")
            else:
                expected = normalize_transcript_token(inventory[word_id].get("word", ""))
                actual = normalize_transcript_token(phone.get("word", ""))
                if actual and expected and actual != expected:
                    errors.append(f"Phoneme {phone_id!r} word text does not match transcript word_id {word_id!r}.")
        errors.extend(_confidence_errors(phone, f"Phoneme {phone_id!r}"))

    return {
        "result": "FAIL" if errors else "PASS",
        "transcript_word_count": len(word_items),
        "phoneme_count": len(phone_items),
        "media_duration_seconds": duration,
        "token_normalization": "unicode_nfc_and_whitespace_collapse",
        "confidence_score_count": sum("confidence" in x for x in word_items + phone_items if isinstance(x, Mapping)),
        "errors": errors,
        "claim": "transcript_word_linkage_confidence_schema_and_media_bounds_checked; confidence_not_calibration",
    }
