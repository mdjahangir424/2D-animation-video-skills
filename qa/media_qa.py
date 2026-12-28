#!/usr/bin/env python3
"""Inspect rendered media for structural, timing, and decode errors."""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import _paths  # noqa: E402,F401  (adds the project folders)

import argparse
import json
import subprocess
import sys
from pathlib import Path


def _probe(path: Path) -> dict:
    result = subprocess.run(
        ["ffprobe", "-v", "error", "-show_streams", "-show_format", "-of", "json", str(path)],
        capture_output=True, text=True, check=True,
    )
    return json.loads(result.stdout)


def audit_media(path, *, require_audio=False, max_av_offset=0.25, duration_tolerance=0.35):
    """Return a machine-readable QA report; never modifies the input video."""
    media = Path(path)
    report = {"file": str(media), "passed": False, "errors": [], "warnings": [], "video": None, "audio": None}
    if not media.is_file():
        report["errors"].append("Output file does not exist.")
        return report
    if media.stat().st_size == 0:
        report["errors"].append("Output file is empty.")
        return report
    try:
        data = _probe(media)
    except (OSError, subprocess.CalledProcessError, json.JSONDecodeError) as exc:
        report["errors"].append(f"ffprobe could not inspect the file: {exc}")
        return report

    streams = data.get("streams", [])
    video = next((s for s in streams if s.get("codec_type") == "video"), None)
    audio = next((s for s in streams if s.get("codec_type") == "audio"), None)
    if video is None:
        report["errors"].append("No video stream found.")
    else:
        report["video"] = {
            "codec": video.get("codec_name"),
            "width": video.get("width"),
            "height": video.get("height"),
            "duration": float(video.get("duration") or data.get("format", {}).get("duration") or 0),
            "start_time": float(video.get("start_time") or 0),
            "frame_rate": video.get("avg_frame_rate"),
        }
        if not report["video"]["width"] or not report["video"]["height"]:
            report["errors"].append("Video stream has invalid dimensions.")
        if report["video"]["duration"] <= 0:
            report["errors"].append("Video stream has no positive duration.")

    if audio is None:
        if require_audio:
            report["errors"].append("Audio stream is required but missing.")
        else:
            report["warnings"].append("No audio stream found; accepted for a silent render.")
    else:
        report["audio"] = {
            "codec": audio.get("codec_name"),
            "duration": float(audio.get("duration") or data.get("format", {}).get("duration") or 0),
            "start_time": float(audio.get("start_time") or 0),
            "sample_rate": audio.get("sample_rate"),
            "channels": audio.get("channels"),
        }
        if report["audio"]["duration"] <= 0:
            report["errors"].append("Audio stream has no positive duration.")
        offset = abs(report["video"]["start_time"] - report["audio"]["start_time"]) if video else 0
        report["av_start_offset"] = round(offset, 4)
        if video and offset > max_av_offset:
            report["errors"].append(
                f"Audio/video start offset {offset:.3f}s exceeds {max_av_offset:.3f}s."
            )
        if video:
            delta = abs(report["video"]["duration"] - report["audio"]["duration"])
            report["av_duration_delta"] = round(delta, 4)
            if delta > duration_tolerance:
                report["warnings"].append(
                    f"Audio/video duration differs by {delta:.3f}s (tolerance {duration_tolerance:.3f}s)."
                )

    try:
        decoded = subprocess.run(
            ["ffmpeg", "-v", "error", "-i", str(media), "-f", "null", "-"],
            capture_output=True, text=True, check=True,
        )
        if decoded.stderr.strip():
            report["warnings"].append(decoded.stderr.strip())
        report["decode_check"] = "passed"
    except (OSError, subprocess.CalledProcessError) as exc:
        detail = getattr(exc, "stderr", "") or str(exc)
        report["errors"].append(f"FFmpeg decode check failed: {detail.strip()}")
        report["decode_check"] = "failed"

    report["passed"] = not report["errors"]
    return report


def main(argv=None):
    parser = argparse.ArgumentParser(description="Audit an MP4 render using ffprobe and FFmpeg.")
    parser.add_argument("video", help="Path to rendered video")
    parser.add_argument("--require-audio", action="store_true", help="Fail if no audio stream exists")
    parser.add_argument("--max-av-offset", type=float, default=0.25, help="Maximum allowed A/V start offset in seconds")
    args = parser.parse_args(argv)
    if args.max_av_offset < 0:
        parser.error("--max-av-offset must be non-negative")
    report = audit_media(args.video, require_audio=args.require_audio, max_av_offset=args.max_av_offset)
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0 if report["passed"] else 1


if __name__ == "__main__":
    sys.exit(main())
