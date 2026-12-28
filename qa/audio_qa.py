#!/usr/bin/env python3
"""Measure rendered audio loudness, peaks, clipping risk, silence, and decode health."""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import _paths  # noqa: E402,F401  (adds the project folders)

import argparse
import array
import math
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



def _quiet_window_rms_dbfs(path: Path, sample_rate=8000, window_seconds=0.25):
    """Estimate low-level background risk from the 10th-percentile short-window RMS.

    This is a conservative screening heuristic, not a calibrated acoustic noise-floor
    measurement; music and intentional ambience can also raise the result.
    """
    result = subprocess.run(
        ["ffmpeg", "-v", "error", "-i", str(path), "-vn", "-ac", "1",
         "-ar", str(sample_rate), "-f", "s16le", "-"],
        capture_output=True, check=True,
    )
    samples = array.array("h")
    raw = result.stdout[:len(result.stdout) - len(result.stdout) % 2]
    samples.frombytes(raw)
    if sys.byteorder != "little":
        samples.byteswap()
    window = max(1, int(sample_rate * window_seconds))
    levels = []
    for start in range(0, len(samples), window):
        chunk = samples[start:start + window]
        if not chunk:
            continue
        rms = math.sqrt(sum(value * value for value in chunk) / len(chunk))
        levels.append(20 * math.log10(max(rms / 32768.0, 1e-6)))
    if not levels:
        return None
    levels.sort()
    return round(levels[int((len(levels) - 1) * 0.10)], 2)


def audit_audio(path, *, silence_threshold_db=-45.0, min_silence_duration=0.5,
                clipping_threshold_db=-1.0, min_loudness_lufs=-30.0,
                max_loudness_lufs=-9.0, max_true_peak_db=-1.0,
                noise_threshold_dbfs=-45.0):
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
        quiet_window_rms = _quiet_window_rms_dbfs(media)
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
        "quiet_window_rms_dbfs_p10": quiet_window_rms,
        "noise_risk_threshold_dbfs": float(noise_threshold_dbfs),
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
    if quiet_window_rms is not None and quiet_window_rms > noise_threshold_dbfs:
        report["warnings"].append(
            f"Quiet-window RMS {quiet_window_rms:.1f} dBFS is above the {noise_threshold_dbfs:.1f} dBFS background-noise review threshold; inspect for room noise or intentional ambience."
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
    parser.add_argument("--noise-threshold-dbfs", type=float, default=-45.0)
    args = parser.parse_args(argv)
    if args.min_silence_duration <= 0:
        parser.error("--min-silence-duration must be positive")
    report = audit_audio(
        args.audio, silence_threshold_db=args.silence_threshold_db,
        min_silence_duration=args.min_silence_duration,
        max_true_peak_db=args.max_true_peak_db,
        noise_threshold_dbfs=args.noise_threshold_dbfs,
    )
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0 if report["passed"] else 1


if __name__ == "__main__":
    sys.exit(main())


def audit_av_sync(path, *, tolerance_seconds=0.12):
    """Check audio/video stream start offsets and duration drift with ffprobe."""
    media = Path(path)
    report = {"file": str(media), "passed": False, "errors": [],
              "video_duration": None, "audio_duration": None,
              "start_offset_seconds": None, "duration_drift_seconds": None}
    try:
        tolerance = float(tolerance_seconds)
    except (TypeError, ValueError):
        report["errors"].append("Sync tolerance must be a positive finite number.")
        return report
    if not (tolerance > 0 and tolerance < float("inf")):
        report["errors"].append("Sync tolerance must be a positive finite number.")
        return report
    if not media.is_file():
        report["errors"].append("Media file does not exist.")
        return report
    try:
        result = subprocess.run(
            ["ffprobe", "-v", "error", "-show_entries",
             "stream=codec_type,duration,start_time", "-of", "json", str(media)],
            capture_output=True, text=True, check=True,
        )
        streams = json.loads(result.stdout).get("streams", [])
    except (OSError, subprocess.CalledProcessError, json.JSONDecodeError) as exc:
        report["errors"].append(f"ffprobe could not inspect media streams: {exc}")
        return report
    video = next((item for item in streams if item.get("codec_type") == "video"), None)
    audio = next((item for item in streams if item.get("codec_type") == "audio"), None)
    if video is None or audio is None:
        report["errors"].append("Both video and audio streams are required for A/V sync validation.")
        return report
    try:
        video_duration = float(video["duration"])
        audio_duration = float(audio["duration"])
        video_start = float(video.get("start_time", 0) or 0)
        audio_start = float(audio.get("start_time", 0) or 0)
    except (KeyError, TypeError, ValueError):
        report["errors"].append("A/V stream timing metadata is incomplete.")
        return report
    offset = audio_start - video_start
    drift = audio_duration - video_duration
    report.update(video_duration=round(video_duration, 4),
                  audio_duration=round(audio_duration, 4),
                  start_offset_seconds=round(offset, 4),
                  duration_drift_seconds=round(drift, 4))
    if abs(offset) > tolerance:
        report["errors"].append(
            f"Audio/video start offset {offset:.3f}s exceeds {tolerance:.3f}s."
        )
    if abs(drift) > tolerance:
        report["errors"].append(
            f"Audio/video duration drift {drift:.3f}s exceeds {tolerance:.3f}s."
        )
    report["passed"] = not report["errors"]
    return report
