"""Local-only evaluation of consented Bengali human recordings against rendered scenes.

The current story compiler authors character speaking intervals, not per-phoneme
mouth tracks. This runner therefore verifies that reviewed word/phone intervals
are covered by the correct character's speaking intervals; it does not claim
phoneme-level mouth-shape synchronization.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import subprocess
from pathlib import Path

from alignment_goldset import validate_goldset


def _probe_audio(path: Path) -> dict:
    raw = subprocess.run(
        ["ffprobe", "-v", "error", "-select_streams", "a:0",
         "-show_entries", "stream=sample_rate,channels,duration",
         "-of", "json", str(path)],
        capture_output=True, text=True, check=True,
    ).stdout
    streams = json.loads(raw).get("streams", [])
    if not streams:
        raise ValueError("Recording has no decodable audio stream.")
    stream = streams[0]
    return {
        "sample_rate_hz": int(stream["sample_rate"]),
        "channels": int(stream["channels"]),
        "duration_seconds": float(stream.get("duration") or 0),
    }


def _decoded_audio_samples(path: Path, *, video: bool) -> list[float]:
    command = ["ffmpeg", "-v", "error", "-i", str(path)]
    if video:
        command += ["-map", "0:a:0"]
    command += ["-vn", "-ac", "1", "-ar", "8000", "-f", "s16le", "-"]
    raw = subprocess.run(command, capture_output=True, check=True).stdout
    usable = raw[:len(raw) - len(raw) % 2]
    samples = [int.from_bytes(usable[i:i + 2], byteorder="little", signed=True)
               for i in range(0, len(usable), 2)]
    return [sample / 32768.0 for sample in samples]


def _audio_identity_diagnostics(recording: Path, video: Path) -> dict:
    """Compare decoded video audio with the consented source, allowing codec delay/gain."""
    source = _decoded_audio_samples(recording, video=False)
    rendered = _decoded_audio_samples(video, video=True)
    sample_rate = 8000
    if len(source) < sample_rate // 2 or len(rendered) < sample_rate // 2:
        raise ValueError("Source or rendered audio is too short for identity comparison.")
    source_duration = len(source) / sample_rate
    rendered_duration = len(rendered) / sample_rate
    duration_delta = abs(source_duration - rendered_duration)
    # AAC priming/padding and container rounding can shift duration slightly.
    # Permit at most 80 ms for short clips, or 0.5% for longer recordings.
    max_duration_delta = max(0.08, source_duration * 0.005)
    if duration_delta > max_duration_delta:
        raise ValueError(
            "Rendered video audio duration differs from the consented recording "
            f"by {duration_delta:.3f}s (maximum {max_duration_delta:.3f}s)."
        )

    # Search a bounded offset window for encoder priming or a small render delay.
    max_lag = round(0.25 * sample_rate)
    best = None
    for lag in range(-max_lag, max_lag + 1, 80):
        source_start = max(0, lag)
        rendered_start = max(0, -lag)
        count = min(len(source) - source_start, len(rendered) - rendered_start)
        if count < sample_rate // 2:
            continue
        # Subsample for a fast, deterministic Pearson correlation calculation.
        a = source[source_start:source_start + count:8]
        b = rendered[rendered_start:rendered_start + count:8]
        if len(a) < 100:
            continue
        mean_a, mean_b = sum(a) / len(a), sum(b) / len(b)
        centered_a = [v - mean_a for v in a]
        centered_b = [v - mean_b for v in b]
        energy_a = sum(v * v for v in centered_a)
        energy_b = sum(v * v for v in centered_b)
        if energy_a <= 1e-8 or energy_b <= 1e-8:
            continue
        correlation = sum(x * y for x, y in zip(centered_a, centered_b)) / math.sqrt(energy_a * energy_b)
        if best is None or correlation > best["correlation"]:
            best = {"correlation": correlation, "lag_samples": lag, "compared_samples": len(a)}
    if best is None:
        raise ValueError("Audio identity comparison has insufficient non-silent signal.")
    result = {
        "method": "decoded_mono_8khz_pearson_correlation",
        "correlation": round(best["correlation"], 6),
        "best_offset_seconds": round(best["lag_samples"] / sample_rate, 4),
        "compared_samples": best["compared_samples"],
        "threshold": 0.90,
        "duration_difference_seconds": round(duration_delta, 4),
        "maximum_duration_difference_seconds": round(max_duration_delta, 4),
        "source_duration_seconds": round(source_duration, 4),
        "rendered_duration_seconds": round(rendered_duration, 4),
    }
    if best["correlation"] < 0.90:
        raise ValueError(
            "Rendered video audio does not match the consented recording "
            f"(decoded correlation {best['correlation']:.3f}, required 0.900)."
        )
    return result


def _intervals(items: list[dict]) -> list[tuple[float, float]]:
    result = []
    for item in items:
        start, end = float(item["start"]), float(item["end"])
        if not math.isfinite(start) or not math.isfinite(end) or start < 0 or end <= start:
            raise ValueError("Reviewed phoneme timeline contains an invalid interval.")
        result.append((start, end))
    return result


def evaluate_human_voice(manifest: dict, dataset_root: str | Path,
                         scene_path: str | Path, video_path: str | Path | None = None,
                         hypothesis_path: str | Path | None = None) -> dict:
    """Validate local consent/provenance and reviewed speech timing against scene speaking intervals."""
    root = Path(dataset_root).resolve()
    scene_file = Path(scene_path).resolve()
    report = {
        "result": "FAIL",
        "evidence_type": "consented_human_recording_local",
        "provenance": {},
        "scene_binding": {},
        "alignment": None,
        "decoded_signal": None,
        "errors": [],
        "limitations": [
            "Manifest validation checks documented provenance and annotation structure, not Bengali annotation quality.",
            "Current compiled scenes expose character speaking intervals, not authored per-phoneme mouth-shape tracks.",
            "Speaking-interval coverage establishes coarse dialogue timing only; it does not prove phoneme-level mouth synchronization.",
            "Decoded mouth/audio activity is a broad signal diagnostic, not phoneme recognition or perceptual certification.",
            "A human audio track substituted into a TTS-authored mouth animation is not human-voice lip-sync evidence.",
        ],
    }

    goldset = validate_goldset(manifest, root)
    report["provenance"] = goldset
    if goldset["result"] != "PASS":
        report["errors"].extend(goldset["errors"])
        return report

    try:
        recording = manifest["recording"]
        audio_path = (root / recording["audio_file"]).resolve()
        measured = _probe_audio(audio_path)
        for key in ("sample_rate_hz", "channels"):
            if measured[key] != recording[key]:
                raise ValueError(f"Recording {key} differs from manifest.")
        if not math.isclose(measured["duration_seconds"], recording["duration_seconds"],
                            rel_tol=0.0, abs_tol=0.08):
            raise ValueError("Recording duration differs from manifest by more than 80 ms.")

        binding = manifest.get("scene_binding")
        if not isinstance(binding, dict):
            raise ValueError("scene_binding metadata is required.")
        for key in ("character_name", "speaker_id", "timeline_source", "transcript_sha256"):
            if not isinstance(binding.get(key), str) or not binding[key].strip():
                raise ValueError(f"scene_binding.{key} is required.")
        if binding["timeline_source"] != "reviewed_human_reference":
            raise ValueError("scene timeline must declare reviewed_human_reference as its source.")
        transcript_hash = hashlib.sha256(
            manifest["transcript"]["text"].encode("utf-8")
        ).hexdigest()
        if binding["transcript_sha256"].lower() != transcript_hash:
            raise ValueError("Scene binding transcript SHA-256 does not match the verified transcript.")

        scene = json.loads(scene_file.read_text(encoding="utf-8"))
        scene_audio = scene.get("audio")
        if not isinstance(scene_audio, str) or not scene_audio.strip():
            raise ValueError("Scene must reference the human recording in its top-level audio field.")
        resolved_scene_audio = (scene_file.parent / scene_audio).resolve()
        if resolved_scene_audio != audio_path:
            raise ValueError("Scene audio path does not resolve to the consented human recording.")

        scene_offset = 0.0
        speaking_intervals = []
        matched_objects = 0
        for scene_index, scene_item in enumerate(scene.get("scenes", [])):
            duration = float(scene_item["duration"])
            if not math.isfinite(duration) or duration <= 0:
                raise ValueError(f"Scene {scene_index} has an invalid duration.")
            for obj in scene_item.get("objects", []):
                if (obj.get("name") == binding["character_name"]
                        and obj.get("speaker_id") == binding["speaker_id"]):
                    matched_objects += 1
                    for interval in obj.get("speaking", []):
                        if not isinstance(interval, list) or len(interval) != 2:
                            raise ValueError("Character speaking intervals must be [start, end] pairs.")
                        start, end = float(interval[0]), float(interval[1])
                        if not math.isfinite(start) or not math.isfinite(end) or start < 0 or end <= start or end > duration + 0.05:
                            raise ValueError("Character speaking interval is invalid or exceeds its scene.")
                        speaking_intervals.append((scene_offset + start, scene_offset + end))
            scene_offset += duration
        if matched_objects == 0 or not speaking_intervals:
            raise ValueError("No matching character with authored speaking intervals was found.")
        if scene_offset + 0.08 < measured["duration_seconds"]:
            raise ValueError("Scene duration is shorter than the consented recording.")

        # Merge adjacent/overlapping intervals across scene boundaries so a
        # reviewed phone spanning two consecutive scenes is not falsely rejected.
        merged_speaking_intervals = []
        for start, end in sorted(speaking_intervals):
            if merged_speaking_intervals and start <= merged_speaking_intervals[-1][1] + 0.05:
                merged_speaking_intervals[-1] = (
                    merged_speaking_intervals[-1][0],
                    max(merged_speaking_intervals[-1][1], end),
                )
            else:
                merged_speaking_intervals.append((start, end))

        reference = manifest["reference"]
        phones = _intervals(reference["phonemes"])
        uncovered = [
            index for index, (start, end) in enumerate(phones)
            if not any(start >= speech_start - 0.05 and end <= speech_end + 0.05
                       for speech_start, speech_end in merged_speaking_intervals)
        ]
        if uncovered:
            raise ValueError(
                f"{len(uncovered)} reviewed phoneme intervals fall outside the matched character's speaking intervals."
            )
        report["scene_binding"] = {
            "result": "PASS",
            "character_name": binding["character_name"],
            "speaker_id": binding["speaker_id"],
            "timeline_source": binding["timeline_source"],
            "matched_scene_objects": matched_objects,
            "speaking_interval_count": len(speaking_intervals),
            "merged_speaking_interval_count": len(merged_speaking_intervals),
            "reviewed_phoneme_count": len(phones),
            "phonemes_covered_by_speaking_intervals": len(phones),
            "coverage": 1.0,
            "claim": "coarse speaker/dialogue timing coverage only; not phoneme-level mouth-shape validation",
            "scene_file": str(scene_file),
        }
        report["provenance"]["measured_audio"] = measured
        report["provenance"]["audio_sha256_verified"] = True

        if hypothesis_path:
            hypothesis = json.loads(Path(hypothesis_path).read_text(encoding="utf-8"))
            from alignment_benchmark import evaluate_alignment
            report["alignment"] = evaluate_alignment(
                {"reference_id": manifest["dataset_id"], **reference}, hypothesis,
            )
        if video_path:
            video_file = Path(video_path).resolve()
            report["audio_identity"] = _audio_identity_diagnostics(audio_path, video_file)
            qa_path = video_file.with_suffix(".human-voice-lipsync-qa.json")
            subprocess.run(
                ["python", str(Path(__file__).with_name("rendered_lipsync_qa.py")),
                 str(Path(video_path).resolve()), str(scene_file),
                 "--report", str(qa_path)],
                check=True,
            )
            report["decoded_signal"] = json.loads(qa_path.read_text(encoding="utf-8"))
        report["result"] = "PASS"
    except (OSError, ValueError, KeyError, TypeError, subprocess.CalledProcessError,
            json.JSONDecodeError) as exc:
        report["errors"].append(str(exc))
    return report


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manifest")
    parser.add_argument("--dataset-root")
    parser.add_argument("--scene", required=True)
    parser.add_argument("--video")
    parser.add_argument("--hypothesis")
    parser.add_argument("-o", "--output", default="human-voice-evaluation.json")
    args = parser.parse_args(argv)
    manifest_path = Path(args.manifest).resolve()
    report = evaluate_human_voice(
        json.loads(manifest_path.read_text(encoding="utf-8")),
        args.dataset_root or manifest_path.parent, args.scene,
        video_path=args.video, hypothesis_path=args.hypothesis,
    )
    Path(args.output).write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n",
                                 encoding="utf-8")
    print(f"Human-voice evaluation: {report['result']} ({args.output})")
    if report["result"] != "PASS":
        raise SystemExit(1)


if __name__ == "__main__":
    main()
