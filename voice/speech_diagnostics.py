"""Review diagnostics and export helpers for Bengali speech/lip-sync timelines.

The diagnostics validate timing structure and speaker attribution. They do not
measure acoustic phoneme boundaries or certify phoneme-perfect synchronization.
"""
from __future__ import annotations

import csv
import io
import math
from collections import defaultdict
from typing import Iterable

from lip_sync import phoneme_to_viseme


def _interval(item: dict) -> tuple[float, float] | None:
    try:
        start, end = float(item["start"]), float(item["end"])
    except (KeyError, TypeError, ValueError):
        return None
    if not math.isfinite(start) or not math.isfinite(end) or start < 0 or end <= start:
        return None
    return start, end


def diagnose_timeline(
    words: Iterable[dict],
    phonemes: Iterable[dict],
    duration: float | None = None,
    minimum_coverage: float = 0.70,
) -> dict:
    """Return a machine-readable review summary for word and phone intervals."""
    word_items, phone_items = list(words), list(phonemes)
    valid_words = [(item, _interval(item)) for item in word_items]
    valid_words = [(item, span) for item, span in valid_words if span]
    valid_phones = [(item, _interval(item)) for item in phone_items]
    valid_phones = [(item, span) for item, span in valid_phones if span]
    warnings = []

    if len(valid_words) != len(word_items):
        warnings.append("Some word intervals are missing, non-finite, negative, or zero-length.")
    if len(valid_phones) != len(phone_items):
        warnings.append("Some phoneme intervals are missing, non-finite, negative, or zero-length.")

    ordered = sorted(valid_phones, key=lambda pair: (pair[1][0], pair[1][1]))
    overlaps = []
    for (left, left_span), (right, right_span) in zip(ordered, ordered[1:]):
        if right_span[0] < left_span[1] - 1e-6:
            overlaps.append({
                "left": left.get("phoneme", ""),
                "right": right.get("phoneme", ""),
                "at": round(right_span[0], 4),
            })
    if overlaps:
        warnings.append("Phoneme intervals overlap; review the word timestamps.")

    covered = set()
    for word, (start, end) in valid_words:
        token = str(word.get("word", "")).strip()
        if any(
            str(phone.get("word", "")).strip() == token
            and span[0] < end and span[1] > start
            for phone, span in valid_phones
        ):
            covered.add(id(word))
    coverage = len(covered) / len(valid_words) if valid_words else 0.0
    if valid_words and coverage < minimum_coverage:
        warnings.append("Phoneme timing coverage is below the configured review threshold.")
    if not valid_words:
        warnings.append("No valid word intervals are available for coverage analysis.")

    outside = []
    if duration is not None:
        try:
            limit = float(duration)
        except (TypeError, ValueError):
            limit = -1
        if not math.isfinite(limit) or limit <= 0:
            warnings.append("Audio duration must be a positive finite number.")
        else:
            outside = [
                {"phoneme": item.get("phoneme", ""), "start": span[0], "end": span[1]}
                for item, span in valid_phones if span[1] > limit + 1e-6
            ]
            if outside:
                warnings.append("Some phoneme intervals extend beyond the audio duration.")

    speakers = defaultdict(int)
    for item, _ in valid_phones:
        speaker = item.get("speaker_id") or item.get("speaker")
        if speaker:
            speakers[str(speaker)] += 1
    if len(speakers) > 1:
        warnings.append("Multiple speaker timelines detected; verify each character is assigned only its own speech.")

    return {
        "word_count": len(word_items),
        "valid_word_count": len(valid_words),
        "phoneme_count": len(phone_items),
        "valid_phoneme_count": len(valid_phones),
        "word_coverage": round(coverage, 3),
        "overlap_count": len(overlaps),
        "overlaps": overlaps,
        "outside_duration_count": len(outside),
        "speakers": dict(sorted(speakers.items())),
        "warnings": warnings,
        "review_required": bool(warnings),
        "timing_claim": "estimated_or_reviewed; not acoustic forced alignment",
    }


def export_review_timeline(words: Iterable[dict], phonemes: Iterable[dict]) -> str:
    """Export word/phone intervals as UTF-8-compatible CSV text for manual review."""
    rows = []
    for item in words:
        span = _interval(item)
        if span:
            rows.append({
                "kind": "word", "start": span[0], "end": span[1],
                "text": item.get("word", ""), "phoneme": "",
                "viseme": "", "speaker_id": item.get("speaker_id", item.get("speaker", "")),
            })
    for item in phonemes:
        span = _interval(item)
        if span:
            phone = str(item.get("phoneme", ""))
            rows.append({
                "kind": "phoneme", "start": span[0], "end": span[1],
                "text": item.get("word", ""), "phoneme": phone,
                "viseme": phoneme_to_viseme(phone),
                "speaker_id": item.get("speaker_id", item.get("speaker", "")),
            })
    rows.sort(key=lambda row: (row["start"], row["end"], row["kind"]))
    output = io.StringIO(newline="")
    fields = ("kind", "start", "end", "text", "phoneme", "viseme", "speaker_id")
    writer = csv.DictWriter(output, fieldnames=fields)
    writer.writeheader()
    writer.writerows(rows)
    return output.getvalue()
