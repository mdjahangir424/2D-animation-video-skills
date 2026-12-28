"""Subtitle timing and metadata-based lip-sync QA for compiled story scenes.

This checks caption timing against speaker timelines and optional phoneme/viseme
metadata. It does not compare against acoustic forced alignment or prove that
the rendered mouth matches the audible waveform.
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import _paths  # noqa: E402,F401  (adds the project folders)

import argparse
import json
import math
from pathlib import Path

from lip_sync import phoneme_to_viseme, viseme_geometry


def _interval(item):
    try:
        start, end = float(item["start"]), float(item["end"])
    except (KeyError, TypeError, ValueError):
        return None
    if not math.isfinite(start) or not math.isfinite(end) or start < 0 or end <= start:
        return None
    return start, end


def _union_duration(intervals):
    if not intervals:
        return 0.0
    merged = []
    for start, end in sorted(intervals):
        if not merged or start > merged[-1][1]:
            merged.append([start, end])
        else:
            merged[-1][1] = max(merged[-1][1], end)
    return sum(end - start for start, end in merged)


def diagnose_scene(
    scene: dict,
    fps: float = 24.0,
    *,
    boundary_tolerance: float = 0.08,
    max_chars_per_second: float = 22.0,
    min_chars_per_second: float = 2.0,
    min_caption_seconds: float = 0.35,
    phone_gap_warning_seconds: float = 0.18,
) -> dict:
    """Audit subtitle spans, speaker timing and available phone-to-viseme data."""
    rate = float(fps)
    settings = (boundary_tolerance, max_chars_per_second, min_chars_per_second,
                min_caption_seconds, phone_gap_warning_seconds)
    if not math.isfinite(rate) or rate <= 0 or any(
        not math.isfinite(float(value)) or float(value) < 0 for value in settings
    ):
        raise ValueError("fps and QA thresholds must be finite and non-negative.")
    if max_chars_per_second <= 0 or min_chars_per_second <= 0:
        raise ValueError("Character-per-second thresholds must be positive.")

    errors, warnings = [], []
    actors = {}
    for obj in scene.get("objects", []):
        if obj.get("type") != "person":
            continue
        speaker = obj.get("speaker_id")
        if speaker is None:
            continue
        key = str(speaker)
        if key in actors:
            errors.append(f"Duplicate character speaker_id: {key!r}.")
        actors[key] = obj

    captions = []
    invalid_caption_count = 0
    for index, caption in enumerate(scene.get("captions", [])):
        span = _interval(caption)
        if span is None:
            invalid_caption_count += 1
            errors.append(f"Caption {index} has invalid start/end timing.")
            continue
        speaker = caption.get("speaker_id")
        captions.append({
            "index": index, "start": span[0], "end": span[1],
            "speaker_id": None if speaker is None else str(speaker),
            "text": str(caption.get("text", "")),
        })
        duration = span[1] - span[0]
        text_length = len(str(caption.get("text", "")).strip())
        if duration < min_caption_seconds:
            warnings.append({
                "type": "caption_too_short", "caption_index": index,
                "duration_seconds": round(duration, 4),
            })
        if text_length:
            cps = text_length / duration
            if cps > max_chars_per_second:
                warnings.append({
                    "type": "reading_speed_high", "caption_index": index,
                    "characters_per_second": round(cps, 2),
                    "threshold": max_chars_per_second,
                })
            elif cps < min_chars_per_second and duration > min_caption_seconds:
                warnings.append({
                    "type": "reading_speed_low", "caption_index": index,
                    "characters_per_second": round(cps, 2),
                    "threshold": min_chars_per_second,
                })

    for left, right in zip(captions, captions[1:]):
        if right["start"] < left["end"] - 1e-9:
            overlap = round(left["end"] - right["start"], 4)
            issue = {
                "type": "caption_overlap", "left_caption": left["index"],
                "right_caption": right["index"], "overlap_seconds": overlap,
                "speaker_ids": [left["speaker_id"], right["speaker_id"]],
            }
            if left["speaker_id"] == right["speaker_id"]:
                errors.append(issue)
            else:
                warnings.append(issue)

    caption_by_speaker = {}
    for caption in captions:
        if caption["speaker_id"] is not None:
            caption_by_speaker.setdefault(caption["speaker_id"], []).append(caption)
            if caption["speaker_id"] not in actors:
                errors.append(
                    f"Caption {caption['index']} speaker_id {caption['speaker_id']!r} "
                    "has no matching character."
                )

    character_reports = []
    for speaker, actor in sorted(actors.items()):
        speaking, invalid_speaking = [], 0
        for raw in actor.get("speaking", []):
            span = _interval({"start": raw[0], "end": raw[1]}) if (
                isinstance(raw, (list, tuple)) and len(raw) == 2
            ) else None
            if span is None:
                invalid_speaking += 1
            else:
                speaking.append(span)
        speaking.sort()
        if invalid_speaking:
            errors.append(f"{speaker!r} has {invalid_speaking} invalid speaking interval(s).")

        speaker_captions = caption_by_speaker.get(speaker, [])
        boundary_deltas = []
        for caption in speaker_captions:
            candidates = [
                interval for interval in speaking
                if interval[0] - boundary_tolerance <= caption["start"] <= interval[1] + boundary_tolerance
                or interval[0] - boundary_tolerance <= caption["end"] <= interval[1] + boundary_tolerance
                or (caption["start"] <= interval[0] and interval[1] <= caption["end"])
            ]
            if not candidates:
                errors.append({
                    "type": "caption_outside_speaker_timeline",
                    "caption_index": caption["index"], "speaker_id": speaker,
                })
                continue
            best = min(candidates, key=lambda pair:
                       abs(pair[0] - caption["start"]) + abs(pair[1] - caption["end"]))
            start_delta = round(caption["start"] - best[0], 4)
            end_delta = round(caption["end"] - best[1], 4)
            boundary_deltas.append({
                "caption_index": caption["index"],
                "start_delta_seconds": start_delta,
                "end_delta_seconds": end_delta,
            })
            if abs(start_delta) > boundary_tolerance or abs(end_delta) > boundary_tolerance:
                warnings.append({
                    "type": "caption_speaker_boundary_drift",
                    "caption_index": caption["index"], "speaker_id": speaker,
                    "start_delta_seconds": start_delta, "end_delta_seconds": end_delta,
                })

        phones, invalid_phones, wrong_owner, outside_speech = [], 0, 0, 0
        for phone in actor.get("phonemes") or []:
            span = _interval(phone)
            if span is None:
                invalid_phones += 1
                continue
            owner = phone.get("speaker_id")
            if owner is not None and str(owner) != speaker:
                wrong_owner += 1
                continue
            if speaking and not any(a - boundary_tolerance <= span[0]
                                    and span[1] <= b + boundary_tolerance for a, b in speaking):
                outside_speech += 1
            phones.append({
                "start": span[0], "end": span[1],
                "phoneme": str(phone.get("phoneme", "")),
                "viseme": phoneme_to_viseme(phone.get("phoneme", "")),
            })
        phones.sort(key=lambda item: (item["start"], item["end"]))
        if invalid_phones:
            errors.append(f"{speaker!r} has {invalid_phones} invalid phoneme interval(s).")
        if wrong_owner:
            errors.append(f"{speaker!r} has {wrong_owner} phoneme interval(s) assigned to another speaker.")
        if outside_speech:
            errors.append(f"{speaker!r} has {outside_speech} phoneme interval(s) outside its speaking timeline.")

        phone_overlaps, phone_gaps = 0, []
        for left, right in zip(phones, phones[1:]):
            delta = right["start"] - left["end"]
            if delta < -1e-6:
                phone_overlaps += 1
            elif delta > phone_gap_warning_seconds:
                phone_gaps.append(round(delta, 4))
        if phone_overlaps:
            errors.append(f"{speaker!r} has {phone_overlaps} overlapping phoneme interval(s).")
        if phone_gaps:
            warnings.append({
                "type": "phoneme_timeline_gaps", "speaker_id": speaker,
                "gap_count": len(phone_gaps), "largest_gap_seconds": max(phone_gaps),
            })

        phone_samples = []
        for phone in phones:
            midpoint = (phone["start"] + phone["end"]) / 2
            shape = viseme_geometry(phone["viseme"])["shape"]
            phone_samples.append({
                "time_seconds": round(midpoint, 4),
                "phoneme": phone["phoneme"], "viseme": phone["viseme"],
                "mouth_shape": shape,
            })

        coverage = []
        for caption in speaker_captions:
            relevant = [
                (max(caption["start"], phone["start"]), min(caption["end"], phone["end"]))
                for phone in phones
                if phone["start"] < caption["end"] and phone["end"] > caption["start"]
            ]
            duration = caption["end"] - caption["start"]
            covered = _union_duration(relevant)
            coverage.append({
                "caption_index": caption["index"],
                "phoneme_coverage_fraction": round(min(1.0, covered / duration), 4),
                "phoneme_count": len(relevant),
            })
            if phones and not relevant:
                warnings.append({
                    "type": "caption_without_phoneme_overlap",
                    "caption_index": caption["index"], "speaker_id": speaker,
                })

        mode = "phoneme_viseme_metadata" if phones else (
            "audio_energy" if actor.get("lip_sync") else "no_lip_sync_metadata"
        )
        if mode == "audio_energy":
            warnings.append({
                "type": "audio_energy_only", "speaker_id": speaker,
                "message": "Mouth activity is not checked against phoneme timing.",
            })
        character_reports.append({
            "speaker_id": speaker, "speaking_interval_count": len(speaking),
            "caption_count": len(speaker_captions), "lip_sync_mode": mode,
            "phoneme_count": len(phones), "caption_boundary_deltas": boundary_deltas,
            "caption_phoneme_coverage": coverage, "viseme_samples": phone_samples,
        })

    result = "FAIL" if errors else ("PASS_WITH_LIMITATION" if warnings else "PASS")
    return {
        "result": result, "fps": rate, "caption_count": len(captions),
        "invalid_caption_count": invalid_caption_count,
        "character_count": len(actors), "characters": character_reports,
        "errors": errors, "warnings": warnings,
        "claim": "subtitle_speaker_timing_and_optional_phoneme_viseme_metadata_checked; acoustic_and_rendered_mouth_sync_not_verified",
        "limitations": [
            "Reading-speed thresholds are heuristics; language, line breaks and viewing distance affect readability.",
            "Phoneme intervals may be estimated from word timing and are not necessarily acoustic forced alignment.",
            "Viseme samples describe intended renderer metadata, not measured mouth motion in decoded video frames.",
            "Audio waveform alignment and human visual/audio review are still required for production sign-off.",
        ],
    }


def audit_config(config: dict, **options) -> dict:
    scenes = [
        {"scene_index": index, **diagnose_scene(scene, config.get("fps", 24), **options)}
        for index, scene in enumerate(config.get("scenes", []))
    ]
    result = "FAIL" if any(scene["result"] == "FAIL" for scene in scenes) else (
        "PASS_WITH_LIMITATION" if any(scene["result"] == "PASS_WITH_LIMITATION" for scene in scenes) else "PASS"
    )
    return {
        "result": result, "scene_count": len(scenes), "scenes": scenes,
        "claim": "subtitle_speaker_timing_and_optional_phoneme_viseme_metadata_checked; acoustic_and_rendered_mouth_sync_not_verified",
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("scene", help="Compiled scene JSON or story config JSON")
    parser.add_argument("-o", "--output", "--report", dest="output", default="subtitle-sync-qa.json")
    parser.add_argument("--boundary-tolerance", type=float, default=0.08)
    parser.add_argument("--max-chars-per-second", type=float, default=22.0)
    parser.add_argument("--min-chars-per-second", type=float, default=2.0)
    parser.add_argument("--min-caption-seconds", type=float, default=0.35)
    args = parser.parse_args(argv)
    config = json.loads(Path(args.scene).read_text(encoding="utf-8"))
    if "scenes" in config:
        report = audit_config(
            config, boundary_tolerance=args.boundary_tolerance,
            max_chars_per_second=args.max_chars_per_second,
            min_chars_per_second=args.min_chars_per_second,
            min_caption_seconds=args.min_caption_seconds,
        )
    else:
        report = diagnose_scene(
            config, boundary_tolerance=args.boundary_tolerance,
            max_chars_per_second=args.max_chars_per_second,
            min_chars_per_second=args.min_chars_per_second,
            min_caption_seconds=args.min_caption_seconds,
        )
    Path(args.output).write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n",
                                 encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=2))
    if report["result"] == "FAIL":
        raise SystemExit(1)


if __name__ == "__main__":
    main()
