#!/usr/bin/env python3
"""Render deterministic 1-minute and 5-minute end-to-end animation fixtures."""
from __future__ import annotations

import argparse
import json
import math
import subprocess
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
import _paths  # noqa: E402,F401

import render
from media_qa import audit_media
from visual_quality_qa import audit_visual_quality

DURATION_SCENES = {60: 4, 300: 10}
WIDTH, HEIGHT, FPS = 640, 360, 4


def build_config(duration: int, audio_path: Path) -> dict:
    """Build a multi-scene story config at the requested exact duration."""
    if duration not in DURATION_SCENES:
        raise ValueError("Duration must be 60 or 300 seconds.")
    count = DURATION_SCENES[duration]
    scene_duration = duration / count
    environments = ["village", "field", "river", "market", "forest",
                    "room", "beach", "classroom", "city", "village"]
    captions = [
        "ভোরের আলোয় গ্রামের নতুন দিনের শুরু",
        "রহিম চাচা মাঠের পথে এগিয়ে চলেন",
        "নদীর ধারে ময়না একটি বাছুর দেখতে পেল",
        "সবাই মিলে বাছুরটিকে নিরাপদে ফিরিয়ে আনে",
        "বিকেলের হাটে গ্রামের মানুষের দেখা হয়",
        "বনের পথে পাখিরা গান গায়",
        "নদীর জলে সূর্যের আলো ঝলমল করে",
        "শিশুরা আনন্দ নিয়ে নতুন কিছু শেখে",
        "দিন শেষে সবাই বাড়ি ফিরে যায়",
        "গ্রামের মানুষ একে অপরের পাশে থাকে",
    ]
    scenes = []
    for index in range(count):
        name = "রহিম" if index % 2 == 0 else "ময়না"
        preset = "man" if index % 2 == 0 else "girl"
        scene = {
            "duration": scene_duration,
            "environment": environments[index % len(environments)],
            "time": ["morning", "day", "sunset", "night"][index % 4],
            "transition": {"type": "fade" if index == 0 else "crossfade", "duration": 0.35},
            "objects": [
                {"type": "person", "name": name, "preset": preset,
                 "character_id": name, "x": WIDTH * 0.5, "y": HEIGHT * 0.84,
                 "size": HEIGHT * 0.55, "lip_sync": True, "expression": "happy",
                 "arm_pose": "explain"},
                {"type": "animal", "name": "cow", "x": WIDTH * 0.78,
                 "y": HEIGHT * 0.93, "size": HEIGHT * 0.22, "facing": -1},
                {"type": "text", "text": captions[index % len(captions)],
                 "x": WIDTH * 0.5, "y": HEIGHT * 0.12, "size": 20,
                 "color": "#FFFFFF", "max_width": WIDTH * 0.86,
                 "stroke": 2, "stroke_color": "#243247"},
            ],
            "captions": [{"start": 1.0, "end": min(scene_duration - 1, 5.0),
                          "text": captions[index % len(captions)]}],
            "mood": "calm",
        }
        scenes.append(scene)
    config = {
        "width": WIDTH, "height": HEIGHT, "fps": FPS,
        "audio": str(audio_path.resolve()),
        "scenes": scenes,
    }
    render.validate(config)
    return config


def create_test_audio(path: Path, duration: int) -> None:
    """Create a deterministic synthetic audio track; this is not a spoken voice."""
    subprocess.run([
        "ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i",
        "sine=frequency=220:sample_rate=22050", "-t", str(duration),
        "-c:a", "aac", "-b:a", "64k", str(path),
    ], check=True)


def probe_video(path: Path) -> dict:
    raw = subprocess.check_output([
        "ffprobe", "-v", "error", "-count_frames",
        "-show_entries",
        "format=duration:stream=codec_type,width,height,avg_frame_rate,nb_read_frames,duration,start_time",
        "-of", "json", str(path),
    ], text=True)
    return json.loads(raw)


def run(duration: int, output_dir: Path) -> dict:
    output_dir.mkdir(parents=True, exist_ok=True)
    audio = output_dir / f"synthetic_audio_{duration}s.m4a"
    config_path = output_dir / f"story_{duration}s.scene.json"
    preview_path = output_dir / f"story_{duration}s_contact_sheet.png"
    video_path = output_dir / f"story_{duration}s.mp4"
    report_path = output_dir / f"story_{duration}s_report.json"

    create_test_audio(audio, duration)
    config = build_config(duration, audio)
    config_path.write_text(json.dumps(config, ensure_ascii=False, indent=2), encoding="utf-8")
    render.preview(str(config_path), str(preview_path))
    render.main(str(config_path), str(video_path))

    metadata = probe_video(video_path)
    streams = metadata.get("streams", [])
    video_stream = next((item for item in streams if item.get("codec_type") == "video"), None)
    audio_stream = next((item for item in streams if item.get("codec_type") == "audio"), None)
    if not video_stream or not audio_stream:
        raise AssertionError("Rendered output must contain both video and audio streams.")

    measured_duration = float(metadata.get("format", {}).get("duration") or 0)
    expected_frames = duration * FPS
    actual_frames = int(video_stream.get("nb_read_frames") or 0)
    if abs(measured_duration - duration) > 0.35:
        raise AssertionError(f"Expected {duration}s output, got {measured_duration:.3f}s.")
    if actual_frames != expected_frames:
        raise AssertionError(f"Expected {expected_frames} frames, got {actual_frames}.")
    if (video_stream.get("width"), video_stream.get("height")) != (WIDTH, HEIGHT):
        raise AssertionError("Rendered output dimensions do not match the configured resolution.")

    media_report = audit_media(str(video_path), require_audio=True)
    if not media_report.get("passed"):
        raise AssertionError("Rendered-media QA failed: " + json.dumps(media_report, ensure_ascii=False))

    visual_contact_sheet = output_dir / f"story_{duration}s_visual_qa_contact_sheet.png"
    visual_report = audit_visual_quality(
        video_path, sample_interval=5.0, contact_sheet=visual_contact_sheet
    )
    if not visual_report.get("passed"):
        raise AssertionError("Rendered visual QA failed: " + json.dumps(visual_report, ensure_ascii=False))

    report = {
        "result": "PASS",
        "target_duration_seconds": duration,
        "measured_duration_seconds": round(measured_duration, 3),
        "resolution": f"{WIDTH}x{HEIGHT}",
        "fps": FPS,
        "expected_video_frames": expected_frames,
        "actual_video_frames": actual_frames,
        "scene_count": len(config["scenes"]),
        "audio_stream": audio_stream.get("codec_type"),
        "audio_source": "synthetic test tone; not narration or a human voice",
        "media_qa": media_report,
        "visual_qa": visual_report,
        "checks": ["scene config validation", "contact-sheet preview generation",
                   "sampled-frame visual QA and contact sheet", "full MP4 render",
                   "expected duration", "frame count", "resolution",
                   "audio/video streams", "full FFmpeg decode"],
    }
    report_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(report, ensure_ascii=True, indent=2))
    return report


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--duration", type=int, choices=sorted(DURATION_SCENES), required=True)
    parser.add_argument("--output-dir", type=Path, default=ROOT / "e2e-output")
    args = parser.parse_args()
    run(args.duration, args.output_dir)


if __name__ == "__main__":
    main()
