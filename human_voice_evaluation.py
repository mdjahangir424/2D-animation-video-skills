"""Local-only evaluation of consented Bengali human recordings against authored lip-sync scenes.

Raw recordings and manifests are read locally. This module never uploads data or calls
external speech services. A PASS establishes provenance and timeline linkage, not
linguistic correctness or perceptual lip-sync.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import subprocess
from pathlib import Path

from alignment_goldset import validate_goldset


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as source:
        for chunk in iter(lambda: source.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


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


def _timeline(items: list[dict]) -> list[tuple[str, float, float]]:
    return [
        (str(item.get("phoneme", "")), round(float(item["start"]), 4),
         round(float(item["end"]), 4))
        for item in items
    ]


def evaluate_human_voice(manifest: dict, dataset_root: str | Path,
                         scene_path: str | Path, video_path: str | Path | None = None,
                         hypothesis_path: str | Path | None = None) -> dict:
    """Validate consented recording provenance and exact reviewed-to-rendered timeline linkage."""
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
            "Manifest validation checks structure and provenance, not Bengali annotation quality.",
            "Timeline equality proves authored linkage only; it does not prove acoustic phoneme correctness.",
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

        matches = []
        for scene_index, item in enumerate(scene.get("scenes", [])):
            for object_index, obj in enumerate(item.get("objects", [])):
                if (obj.get("name") == binding["character_name"]
                        and obj.get("speaker_id") == binding["speaker_id"]):
                    matches.append((scene_index, object_index, obj))
        if len(matches) != 1:
            raise ValueError("Exactly one scene character must match character_name and speaker_id.")

        _, _, character = matches[0]
        authored = character.get("phonemes")
        reference = manifest["reference"]["phonemes"]
        if not isinstance(authored, list) or not authored:
            raise ValueError("Matched character has no authored phoneme timeline.")
        if _timeline(authored) != _timeline(reference):
            raise ValueError("Authored scene phoneme timeline differs from the reviewed human reference.")
        report["scene_binding"] = {
            "result": "PASS",
            "character_name": binding["character_name"],
            "speaker_id": binding["speaker_id"],
            "timeline_source": binding["timeline_source"],
            "phoneme_count": len(authored),
            "timeline_match": True,
            "scene_file": str(scene_file),
        }
        report["provenance"]["measured_audio"] = measured
        report["provenance"]["audio_sha256_verified"] = True

        if hypothesis_path:
            hypothesis = json.loads(Path(hypothesis_path).read_text(encoding="utf-8"))
            from alignment_benchmark import evaluate_alignment
            report["alignment"] = evaluate_alignment(
                {"reference_id": manifest["dataset_id"], **manifest["reference"]},
                hypothesis,
            )
        if video_path:
            qa_path = Path(video_path).with_suffix(".human-voice-lipsync-qa.json")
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
