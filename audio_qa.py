#!/usr/bin/env python3
"""Measure rendered audio loudness, peaks, clipping risk, silence, and decode health."""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from pathlib import Path


def _probe_audio(path: Path) -> dict:
    result = subprocess.run(
        ["ffprobe", "-v", "error", "-select_streams", "a:0",
         "-show_streams", "-show_format", "-of", "json", str(path)],
        capture_output=True, text=True, check=True,
    )
    data = json.loads(result.stdout)
    streams = data.get("streams", [])
    return {"stream": streams[0] if streams else None, "format": data.get("format", {})}


def _run_filter(path: Path, audio_filter: str) -> str:
    result = subprocess.run(
        ["ffmpeg", "-hide_banner", "-nostats", "-i", str(path),
         "-vn", "-af", audio_filter, "-f", "null", "-"],
        capture_output=True, text=True, check=True,
    )
    return result.stderr


def _number(pattern: str, text: str) -> float | None:
    match = re.search(pattern, text, re.I)
    if not match:
        return None
    try:
        value = float(match.group(1))
    except ValueError:
        return None
    return value if value == value and abs(value) != float("inf") else None


def audit_audio(path, *, silence_threshold_db=-45.0, min_silence_duration=0.5,
                clipping_threshold_db=-1.0, min_loudness_lufs=-30.0,
                max_loudness_lufs=-9.0, max_true_peak_db=-1.0):
    """Return audio diagnostics; warnings are advisory and do not alter source media."""
    media = Path(path)
    report = {"file": str(media), "passed": False, "errors": [], "warnings": [],
              "audio": None, "measurements": {}, "silence": []}
    if not media.is_file():
        report["errors"].append("Audio file does not exist.")
        return report
    if media.stat().st_size == 0:
        report["errors"].append("Audio file is empty.")
        return report
    try:
        probed = _probe_audio(media)
    except (OSError, subprocess.CalledProcessError, json.JSONDecodeError) as exc:
        report["errors"].append(f"ffprobe could not inspect the audio: {exc}")
        return report
    stream = probed["stream"]
    if stream is None:
        report["errors"].append("No audio stream found.")
        return report
    duration = float(stream.get("duration") or probed["format"].get("duration") or 0)
    report["audio"] = {
        "codec": stream.get("codec_name"),
        "duration": duration,
        "sample_rate": int(stream.get("sample_rate") or 0),
        "channels": int(stream.get("channels") or 0),
    }
    if duration <= 0:
        report["errors"].append("Audio stream has no positive duration.")
        return report

    try:
        loudness = _run_filter(media, "ebur128=peak=true")
        stats = _run_filter(media, "astats=metadata=1:reset=0")
        silence_log = _run_filter(
            media, f"silencedetect=noise={silence_threshold_db}dB:d={min_silence_duration}"
        )
    except (OSError, subprocess.CalledProcessError) as exc:
        detail = getattr(exc, "stderr", "") or str(exc)
        report["errors"].append(f"FFmpeg audio analysis failed: {detail.strip()}")
        return report

    integrated = _number(r"\bI:\s*(-?\d+(?:\.\d+)?)\s*LUFS", loudness)
    loudness_range = _number(r"\bLRA:\s*(-?\d+(?:\.\d+)?)\s*LU", loudness)
    true_peak = _number(r"\bPeak:\s*(-?\d+(?:\.\d+)?)\s*dBFS", loudness)
    sample_peak = _number(r"Peak level dB:\s*(-?\d+(?:\.\d+)?)", stats)
    rms = _number(r"RMS level dB:\s*(-?\d+(?:\.\d+)?)", stats)
    report["measurements"] = {
        "integrated_loudness_lufs": integrated,
        "loudness_range_lu": loudness_range,
        "true_peak_dbfs": true_peak,
        "sample_peak_dbfs": sample_peak,
        "rms_level_dbfs": rms,
        "silence_threshold_db": float(silence_threshold_db),
        "minimum_silence_duration_seconds": float(min_silence_duration),
    }
    if integrated is None:
        report["warnings"].append("Integrated loudness could not be measured (audio may be silent or too short).")
    elif integrated < min_loudness_lufs:
        report["warnings"].append(
            f"Integrated loudness {integrated:.1f} LUFS is below the {min_loudness_lufs:.1f} LUFS target floor."
        )
    elif integrated > max_loudness_lufs:
        report["warnings"].append(
            f"Integrated loudness {integrated:.1f} LUFS exceeds the {max_loudness_lufs:.1f} LUFS target ceiling."
        )
    if true_peak is not None and true_peak > max_true_peak_db:
        report["warnings"].append(
            f"True peak {true_peak:.1f} dBFS exceeds the {max_true_peak_db:.1f} dBFS ceiling."
        )
    if sample_peak is not None and sample_peak >= clipping_threshold_db:
        report["warnings"].append(
            f"Sample peak {sample_peak:.1f} dBFS is at or above the clipping-risk threshold."
        )

    starts = [float(x) for x in re.findall(r"silence_start:\s*(-?\d+(?:\.\d+)?)", silence_log)]
    ends = [float(x) for x in re.findall(r"silence_end:\s*(-?\d+(?:\.\d+)?)", silence_log)]
    for index, start in enumerate(starts):
        end = ends[index] if index < len(ends) else duration
        report["silence"].append({
            "start": round(max(0.0, start), 3),
            "end": round(min(duration, end), 3),
            "duration": round(max(0.0, min(duration, end) - max(0.0, start)), 3),
            "trailing": index >= len(ends),
        })
    if report["silence"]:
        report["warnings"].append(f"Detected {len(report['silence'])} silence interval(s) at the configured threshold.")
    full_track_silence = (
        bool(report["silence"])
        and report["silence"][0]["start"] <= 0.01
        and report["silence"][-1]["end"] >= duration - 0.05
        and sum(item["duration"] for item in report["silence"]) >= duration - 0.05
    )
    if (rms is not None and rms <= silence_threshold_db) or full_track_silence:
        report["warnings"].append("The audio track is effectively silent at the configured threshold.")

    report["passed"] = not report["errors"]
    return report


def main(argv=None):
    parser = argparse.ArgumentParser(description="Audit audio loudness, peaks, silence, and decode health.")
    parser.add_argument("audio", help="Path to an audio file or video containing audio")
    parser.add_argument("--silence-threshold-db", type=float, default=-45.0)
    parser.add_argument("--min-silence-duration", type=float, default=0.5)
    parser.add_argument("--max-true-peak-db", type=float, default=-1.0)
    args = parser.parse_args(argv)
    if args.min_silence_duration <= 0:
        parser.error("--min-silence-duration must be positive")
    report = audit_audio(
        args.audio, silence_threshold_db=args.silence_threshold_db,
        min_silence_duration=args.min_silence_duration,
        max_true_peak_db=args.max_true_peak_db,
    )
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0 if report["passed"] else 1


if __name__ == "__main__":
    sys.exit(main())
