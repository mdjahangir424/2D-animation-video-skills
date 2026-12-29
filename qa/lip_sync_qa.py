"""Speaker-aware lip-sync QA for compiled dialogue scenes."""
from __future__ import annotations
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import _paths  # noqa: E402,F401  (adds the project folders)

import argparse
import json
import math
from pathlib import Path
from lip_sync import phoneme_to_viseme, viseme_at, viseme_geometry\nfrom transcript_timeline_validation import validate_transcript_timeline


def _span(item):
    try:
        start, end = float(item["start"]), float(item["end"])
    except (KeyError, TypeError, ValueError):
        return None
    if not math.isfinite(start) or not math.isfinite(end) or start < 0 or end <= start:
        return None
    return start, end


def _covered(intervals, span, tolerance):
    return any(a - tolerance <= span[0] and span[1] <= b + tolerance for a, b in intervals)


def diagnose_scene(scene: dict, fps: float = 24.0) -> dict:
    """Check caption ownership, speaking intervals and optional phoneme-to-viseme data."""
    rate = float(fps)
    if not math.isfinite(rate) or rate <= 0:
        raise ValueError("fps must be a positive finite number")
    tolerance = 1.0 / rate
    errors, warnings, actors = [], [], {}
    duplicate_ids = set()
    for obj in scene.get("objects", []):
        if obj.get("type") != "person":
            continue
        speaker = obj.get("speaker_id")
        if not speaker:
            warnings.append("A person object has no speaker_id.")
            continue
        speaker = str(speaker)
        if speaker in actors:
            duplicate_ids.add(speaker)
        actors[speaker] = obj
    if duplicate_ids:
        errors.append("Duplicate character speaker_id values: " + ", ".join(sorted(duplicate_ids)))

    captions_by_speaker = {}
    invalid_captions = 0
    for caption in scene.get("captions", []):
        span = _span(caption)
        if span is None:
            invalid_captions += 1
            continue
        speaker = caption.get("speaker_id")
        if speaker is None:
            continue
        speaker = str(speaker)
        captions_by_speaker.setdefault(speaker, []).append(span)
        actor = actors.get(speaker)
        if actor is None:
            errors.append(f"Caption speaker_id {speaker!r} has no matching character.")
            continue
        intervals = []
        for raw in actor.get("speaking", []):
            if isinstance(raw, (list, tuple)) and len(raw) == 2:
                try:
                    a, b = float(raw[0]), float(raw[1])
                    if math.isfinite(a) and math.isfinite(b) and a >= 0 and b > a:
                        intervals.append((a, b))
                except (TypeError, ValueError):
                    pass
        if not _covered(intervals, span, tolerance):
            errors.append(f"Caption for {speaker!r} is not covered by that character's speaking intervals.")
    if invalid_captions:
        errors.append(f"{invalid_captions} caption(s) have invalid timing intervals.")

    character_reports = []
    for speaker, actor in sorted(actors.items()):
        intervals, invalid = [], 0
        for raw in actor.get("speaking", []):
            span = _span({"start": raw[0], "end": raw[1]}) if isinstance(raw, (list, tuple)) and len(raw) == 2 else None
            if span is None:
                invalid += 1
            else:
                intervals.append(span)
        intervals.sort()
        for left, right in zip(intervals, intervals[1:]):
            if right[0] < left[1] - tolerance:
                warnings.append(f"Speaking intervals overlap for {speaker!r}; verify turn-taking.")
        if invalid:
            errors.append(f"{speaker!r} has {invalid} invalid speaking interval(s).")
        if not actor.get("lip_sync"):
            warnings.append(f"{speaker!r} has no lip_sync renderer flag.")

        phones = actor.get("phonemes") or []
        sampled, invalid_phones, ownership_errors = [], 0, 0
        phone_ids, provenance_counts = set(), {}
        duplicate_phone_ids, missing_word_ids, invalid_provenance = 0, 0, 0
        phone_spans = []
        for phone in phones:
            span = _span(phone)
            if span is None:
                invalid_phones += 1
                continue
            phone_spans.append(span)
            phone_id = phone.get("phone_id")
            if phone_id is not None:
                if not str(phone_id).strip() or str(phone_id) in phone_ids:
                    duplicate_phone_ids += 1
                phone_ids.add(str(phone_id))
            if "phone_id" in phone and not str(phone.get("word_id", "")).strip():
                missing_word_ids += 1
            source = phone.get("timing_source")
            if source is not None:
                if not isinstance(source, str) or source not in {"estimated", "reviewed", "forced_alignment"}:
                    invalid_provenance += 1
                else:
                    provenance_counts[source] = provenance_counts.get(source, 0) + 1
            owner = phone.get("speaker_id")
            if owner is not None and str(owner) != speaker:
                ownership_errors += 1
                continue
            if intervals and not _covered(intervals, span, tolerance):
                ownership_errors += 1
                continue
            viseme = phoneme_to_viseme(phone.get("phoneme", ""))
            state = viseme_at((span[0] + span[1]) / 2, [phone], blend=0)
            shape = viseme_geometry(state["viseme"], state["opening"])["shape"]
            sampled.append({"phoneme": str(phone.get("phoneme", "")), "viseme": viseme,
                            "start": round(span[0], 4), "end": round(span[1], 4),
                            "mouth_shape": shape})
        if invalid_phones:
            errors.append(f"{speaker!r} has {invalid_phones} invalid phoneme interval(s).")
        for left, right in zip(phone_spans, phone_spans[1:]):
            if right[0] < left[0]:
                errors.append(f"{speaker!r} has phoneme intervals out of chronological order.")
                break
            if right[0] < left[1]:
                errors.append(f"{speaker!r} has overlapping phoneme intervals.")
                break
        if ownership_errors:
            errors.append(f"{speaker!r} has {ownership_errors} phoneme interval(s) outside its speaker timeline.")
        if duplicate_phone_ids:
            errors.append(f"{speaker!r} has {duplicate_phone_ids} duplicate or empty phone_id value(s).")
        if missing_word_ids:
            errors.append(f"{speaker!r} has {missing_word_ids} phone entry/entries with phone_id but no word_id.")
        if invalid_provenance:
            errors.append(f"{speaker!r} has {invalid_provenance} phone entry/entries with invalid timing_source.")
        mode = "phoneme_viseme" if phones else ("audio_energy" if actor.get("lip_sync") else "none")
        if mode == "audio_energy":
            warnings.append(f"{speaker!r} uses audio-energy mouth motion; phoneme-accurate timing is not verified.")
        character_reports.append({
            "speaker_id": speaker, "speaking_interval_count": len(intervals),
            "caption_count": len(captions_by_speaker.get(speaker, [])),
            "lip_sync_mode": mode, "phoneme_count": len(phones), "sampled_visemes": sampled,
            "timing_provenance_counts": provenance_counts,
        })

    transcript_validation = None
    if "transcript_words" in scene or "media_duration_seconds" in scene:
        all_phones = [phone for actor in actors.values() for phone in (actor.get("phonemes") or [])]
        transcript_validation = validate_transcript_timeline(
            scene.get("transcript_words"), all_phones, scene.get("media_duration_seconds")
        )
        if transcript_validation["result"] == "FAIL":
            errors.extend(transcript_validation["errors"])

    result = "FAIL" if errors else ("PASS_WITH_LIMITATION" if warnings else "PASS")
    return {
        "result": result, "fps": rate, "character_count": len(actors),
        "dialogue_speaker_count": len(captions_by_speaker),
        "narration_caption_count": sum(
            1 for c in scene.get("captions", [])
            if c.get("speaker_id") is None and c.get("speaker") == "narrator"
        ),
        "characters": character_reports, "transcript_validation": transcript_validation, "errors": errors, "warnings": warnings,
        "claim": "speaker_timeline_and_renderer_data_checked; acoustic_forced_alignment_not_verified",
    }


def main():
    parser = argparse.ArgumentParser(description="Run speaker-aware lip-sync QA on a compiled scene JSON.")
    parser.add_argument("scene")
    parser.add_argument("-o", "--output", default="lip-sync-qa.json")
    args = parser.parse_args()
    config = json.loads(Path(args.scene).read_text(encoding="utf-8"))
    scenes = [{"scene_index": i, **diagnose_scene(s, config.get("fps", 24))}
              for i, s in enumerate(config.get("scenes", []))]
    result = "FAIL" if any(s["result"] == "FAIL" for s in scenes) else (
        "PASS_WITH_LIMITATION" if any(s["result"] == "PASS_WITH_LIMITATION" for s in scenes) else "PASS"
    )
    report = {"result": result, "scene_count": len(scenes), "scenes": scenes,
              "claim": "speaker_timeline_and_renderer_data_checked; acoustic_forced_alignment_not_verified"}
    Path(args.output).write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, ensure_ascii=True, indent=2))
    if result == "FAIL":
        raise SystemExit(1)


if __name__ == "__main__":
    main()
