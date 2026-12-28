"""Measure decoded mouth-region motion against decoded audio energy.

This is a conservative QA signal for this repository's procedural character renderer.
It uses scene geometry to locate each character's mouth ROI, then inspects actual
decoded MP4 pixels and audio samples. It is not a phoneme aligner or face detector.
"""
from __future__ import annotations

import argparse
import array
import json
import math
import subprocess
import sys
import tempfile
from pathlib import Path

from PIL import Image

PRESET_HEAD = {
    "boy": 0.205, "girl": 0.205, "man": 0.17, "woman": 0.17,
    "elder": 0.175, "teacher": 0.175,
}


def _run(command):
    return subprocess.run(command, capture_output=True, text=True, check=True)


def _probe(video: Path) -> dict:
    raw = _run([
        "ffprobe", "-v", "error", "-show_entries",
        "stream=codec_type,width,height,avg_frame_rate:format=duration",
        "-of", "json", str(video),
    ]).stdout
    data = json.loads(raw)
    stream = next((s for s in data.get("streams", []) if s.get("codec_type") == "video"), None)
    audio = next((s for s in data.get("streams", []) if s.get("codec_type") == "audio"), None)
    if not stream:
        raise ValueError("Video stream is missing.")
    numerator, denominator = (stream.get("avg_frame_rate") or "0/1").split("/")
    fps = float(numerator) / max(1.0, float(denominator))
    return {
        "width": int(stream["width"]), "height": int(stream["height"]),
        "fps": fps, "duration": float(data.get("format", {}).get("duration") or 0),
        "has_audio": audio is not None,
    }


def _audio_rms(video: Path, fps: float, duration: float, sample_rate: int = 8000):
    raw = subprocess.run([
        "ffmpeg", "-hide_banner", "-loglevel", "error", "-i", str(video),
        "-vn", "-ac", "1", "-ar", str(sample_rate), "-f", "s16le", "-",
    ], capture_output=True, check=True).stdout
    samples = array.array("h")
    samples.frombytes(raw[:len(raw) - len(raw) % 2])
    if sys.byteorder != "little":
        samples.byteswap()
    window = max(1, round(sample_rate / fps))
    count = min(math.ceil(duration * fps), math.ceil(len(samples) / window))
    levels = []
    for index in range(count):
        chunk = samples[index * window:(index + 1) * window]
        if not chunk:
            break
        levels.append(math.sqrt(sum(v * v for v in chunk) / len(chunk)) / 32768.0)
    return levels


def _mouth_pixel_ratio(image: Image.Image) -> float:
    """Fraction of ROI pixels matching the renderer's burgundy/pink mouth palette."""
    rgb = image.convert("RGB")
    pixels = list(rgb.getdata())
    if not pixels:
        return 0.0
    mouth = sum(
        1 for red, green, blue in pixels
        if red >= 65 and red > green * 1.28 and red > blue * 1.12
        and green < 190
    )
    return mouth / len(pixels)


def _mouth_roi(obj: dict, frame_size: tuple[int, int], scene: dict | None = None,
               timestamp: float = 0.0):
    """Project a renderer-derived mouth ROI through actor motion and camera transforms."""
    from render import pan_offset, shot_view, value_at
    from characters import acting_at, _motion
    from body_mechanics import resolve_body_mechanics

    width, height = frame_size
    duration = float((scene or {}).get("duration", 1.0))
    actor = value_at(obj, timestamp, duration)
    size = float(actor.get("size", 180))
    preset = str(actor.get("preset", "boy"))
    head = float(actor.get("head", PRESET_HEAD.get(preset, PRESET_HEAD["boy"])))
    scroll = pan_offset(scene, timestamp) if scene else 0.0
    x = float(actor["x"]) - scroll
    y = float(actor["y"]) - size * (0.66 + 0.44 * head)

    # Mirror the renderer's inferred travel-facing/profile state for moving actors.
    destination_x = obj.get("to", {}).get("x")
    if destination_x is not None and destination_x != obj.get("x"):
        moving = float(obj.get("start", 0)) < timestamp < float(obj.get("end", duration))
        actor["walk"] = moving and obj.get("walk", True)
        if "facing" not in obj:
            actor["facing"] = -1 if moving and destination_x < obj["x"] else 1
        if moving and obj.get("gait") == "run" and "view" not in obj:
            actor["view"] = "side"

    # Match the renderer's head bob, nod and jump offsets at this exact sample.
    state = acting_at(actor, timestamp)
    walking, running, gait_phase, gait, bob = _motion(actor, timestamp, state)
    mechanics = resolve_body_mechanics(actor, timestamp, walking, running, gait)
    y += size * (bob + state["head_nod"] * head - state["jump"])

    # Profile mouth geometry follows the head's body-mechanics lean and facing.
    turn_scale = max(0.2, float(state.get("turn", 1.0)))
    if state.get("view") == "side":
        facing = -1 if int(state.get("facing", 1)) < 0 else 1
        profile_offset = mechanics["lean"] * 1.4 + head * 0.62
        x += facing * size * profile_offset * turn_scale

    scale = 1.0
    if scene:
        view = shot_view(scene, frame_size, timestamp, scroll)
        if view:
            left, top, zoom = view
            x, y, scale = (x - left) * zoom, (y - top) * zoom, scale * zoom

        camera = scene.get("camera") or {}
        if camera:
            start = float(camera.get("start", 0))
            end = float(camera.get("end", duration))
            from render import ease
            progress = ease((timestamp - start) / max(end - start, 1e-6),
                            camera.get("easing", "smooth"))
            origin, target = camera.get("from", {}), camera.get("to", {})
            ox, oy = float(origin.get("x", 0)), float(origin.get("y", 0))
            tx, ty = float(target.get("x", ox)), float(target.get("y", oy))
            zoom0 = float(origin.get("zoom", 1))
            zoom1 = float(target.get("zoom", zoom0))
            camera_zoom = zoom0 + (zoom1 - zoom0) * progress
            center_x = width / 2 + ox + (tx - ox) * progress
            center_y = height / 2 + oy + (ty - oy) * progress
            x = (x - center_x) * camera_zoom + width / 2
            y = (y - center_y) * camera_zoom + height / 2
            scale *= camera_zoom

    radius = size * head * scale
    half_w = max(3, round(radius * (0.42 if state.get("view") != "side" else 0.34) * turn_scale))
    half_h = max(3, round(radius * 0.27))
    left, top = round(x - half_w), round(y - half_h)
    right, bottom = round(x + half_w), round(y + half_h)
    left, top = max(0, left), max(0, top)
    right, bottom = min(width, right), min(height, bottom)
    if right - left < 3 or bottom - top < 3:
        return None
    return left, top, right, bottom


def _pearson(left, right):
    if len(left) != len(right) or len(left) < 3:
        return None
    mean_l, mean_r = sum(left) / len(left), sum(right) / len(right)
    centered_l = [v - mean_l for v in left]
    centered_r = [v - mean_r for v in right]
    denom = math.sqrt(sum(v * v for v in centered_l) * sum(v * v for v in centered_r))
    if denom <= 1e-12:
        return None
    return sum(a * b for a, b in zip(centered_l, centered_r)) / denom


def _best_alignment(mouth, audio, max_lag_frames):
    best = None
    for lag in range(-max_lag_frames, max_lag_frames + 1):
        pairs = [
            (mouth[i], audio[i + lag])
            for i in range(len(mouth))
            if 0 <= i + lag < len(audio)
        ]
        if len(pairs) < 8:
            continue
        score = _pearson([p[0] for p in pairs], [p[1] for p in pairs])
        if score is not None and (best is None or score > best["correlation"]):
            best = {"correlation": round(score, 4), "lag_frames": lag,
                    "sample_count": len(pairs)}
    return best


def analyze_rendered_lipsync(video_path, story_config, *, sample_fps=None,
                             max_lag_seconds=0.25, min_samples=12,
                             min_correlation=0.20):
    """Inspect decoded MP4 mouth pixels and audio; return evidence and limitations."""
    video = Path(video_path)
    report = {
        "result": "FAIL", "video": str(video), "characters": [],
        "errors": [], "warnings": [], "method": "decoded_mouth_roi_color_activity_vs_decoded_audio_rms",
        "claim": "decoded mouth-region pixel activity and audio-energy timing compared; phoneme correctness not verified",
    }
    if not isinstance(story_config, dict) or not isinstance(story_config.get("scenes"), list):
        report["errors"].append("Story config must contain a scenes array.")
        return report
    if not video.is_file():
        report["errors"].append("Video file does not exist.")
        return report
    try:
        metadata = _probe(video)
        if not metadata["has_audio"]:
            report["errors"].append("Video has no audio stream.")
            return report
        rate = float(sample_fps or story_config.get("fps") or metadata["fps"])
        if not math.isfinite(rate) or rate <= 0 or max_lag_seconds < 0 or min_samples < 3:
            report["errors"].append("Invalid sampling or alignment configuration.")
            return report
        rate = min(rate, metadata["fps"])
        duration = metadata["duration"]
        audio = _audio_rms(video, rate, duration)
        frame_count = min(len(audio), math.ceil(duration * rate))
        if frame_count < min_samples:
            report["errors"].append("Not enough decoded audio samples for analysis.")
            return report
        scene_spans, offset = [], 0.0
        for index, scene in enumerate(story_config["scenes"]):
            scene_duration = float(scene.get("duration", 0))
            if scene_duration <= 0 or not math.isfinite(scene_duration):
                report["errors"].append(f"Scene {index} has invalid duration.")
                continue
            scene_spans.append((offset, offset + scene_duration, scene))
            offset += scene_duration
        if report["errors"]:
            return report
        with tempfile.TemporaryDirectory(prefix="ng35-mouth-qa-") as temp:
            pattern = Path(temp) / "frame-%07d.png"
            _run([
                "ffmpeg", "-hide_banner", "-loglevel", "error", "-i", str(video),
                "-vf", f"fps={rate:.8f}", "-vsync", "0", str(pattern),
            ])
            frame_paths = sorted(Path(temp).glob("frame-*.png"))
            frame_count = min(frame_count, len(frame_paths))
            if frame_count < min_samples:
                report["errors"].append("Not enough decoded video frames for analysis.")
                return report
            report["video_metadata"] = metadata
            report["sample_fps"] = rate
            report["decoded_frame_count"] = frame_count
            report["audio_sample_count"] = len(audio)
            max_lag = round(max_lag_seconds * rate)
            actors = {}
            for scene_start, scene_end, scene in scene_spans:
                if scene.get("camera") or scene.get("pan") or scene.get("shots"):
                    report["warnings"].append(
                        "Camera/pan/shot transforms and renderer head bob, nod, jump, profile lean and turn compression are projected into per-frame mouth ROIs; occlusion remains approximate."
                    )
                for obj in scene.get("objects", []):
                    if obj.get("type") != "person" or not obj.get("lip_sync"):
                        continue
                    speaker = str(obj.get("speaker_id") or obj.get("character_id") or obj.get("name") or "unnamed")
                    key = (speaker, scene_start, scene_end)
                    actors[key] = (obj, scene_start, scene_end)
            for (speaker, scene_start, scene_end), (obj, _, _) in actors.items():
                speaking = obj.get("speaking") or []
                if not speaking:
                    report["warnings"].append(
                        f"{speaker}: no speaking intervals; correlation uses the full scene window."
                    )
                values, levels, times = [], [], []
                with Image.open(frame_paths[0]) as first:
                    frame_size = first.size
                for index in range(frame_count):
                    timestamp = index / rate
                    if not scene_start <= timestamp < scene_end:
                        continue
                    local_time = timestamp - scene_start
                    if speaking and not any(float(a) <= local_time <= float(b) for a, b in speaking):
                        continue
                    roi = _mouth_roi(obj, frame_size, scene, local_time)
                    if roi is None:
                        continue
                    with Image.open(frame_paths[index]) as frame:
                        values.append(_mouth_pixel_ratio(frame.crop(roi)))
                    levels.append(audio[index])
                    times.append(round(timestamp, 4))
                if not values:
                    report["warnings"].append(f"{speaker}: projected mouth ROI is outside the decoded frame.")
                    continue
                if len(values) < min_samples:
                    report["warnings"].append(
                        f"{speaker}: only {len(values)} in-dialogue samples; at least {min_samples} are recommended."
                    )
                    continue
                aligned = _best_alignment(values, levels, max_lag)
                item = {
                    "speaker_id": speaker, "scene_start_seconds": round(scene_start, 4),
                    "scene_end_seconds": round(scene_end, 4), "sample_count": len(values),
                    "mouth_activity_min": round(min(values), 6),
                    "mouth_activity_max": round(max(values), 6),
                    "mouth_activity_range": round(max(values) - min(values), 6),
                    "audio_rms_min": round(min(levels), 6),
                    "audio_rms_max": round(max(levels), 6),
                    "best_alignment": aligned,
                    "timestamps_seconds": times,
                }
                if aligned is None:
                    item["status"] = "INSUFFICIENT_VARIATION"
                    report["warnings"].append(f"{speaker}: mouth or audio signal has insufficient variation.")
                elif aligned["correlation"] < min_correlation:
                    item["status"] = "LOW_CORRELATION_REVIEW"
                    report["warnings"].append(
                        f"{speaker}: decoded mouth/audio correlation is below {min_correlation:.2f}; inspect the clip."
                    )
                else:
                    item["status"] = "CORRELATION_OBSERVED"
                report["characters"].append(item)
        if not report["characters"]:
            report["errors"].append("No analyzable lip-sync character regions were found.")
            return report
        report["result"] = "PASS_WITH_LIMITATION" if report["warnings"] else "PASS"
        report["limitations"] = [
            "Mouth ROIs follow this renderer's scene geometry, head bob/nod, jump and profile lean; overlapping foreground objects and unusual poses can still reduce accuracy.",
            "The pixel mask detects the renderer's burgundy/pink mouth palette and may not generalize to arbitrary artwork or color themes.",
            "Audio RMS correlation measures activity timing, not phoneme identity, pronunciation, or semantic correctness.",
            "A high correlation is not proof of perceptually correct lip-sync; review representative voiced renders with sound.",
        ]
        return report
    except (OSError, ValueError, KeyError, TypeError, subprocess.CalledProcessError) as exc:
        detail = getattr(exc, "stderr", "") or str(exc)
        report["errors"].append(f"Decoded audio/video analysis failed: {detail.strip()}")
        return report


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("video", help="Rendered MP4 with audio")
    parser.add_argument("story", help="The exact story JSON used to render the MP4")
    parser.add_argument("--sample-fps", type=float)
    parser.add_argument("--max-lag-seconds", type=float, default=0.25)
    parser.add_argument("--min-samples", type=int, default=12)
    parser.add_argument("--min-correlation", type=float, default=0.20)
    parser.add_argument("--report", default="rendered-lipsync-qa.json")
    args = parser.parse_args(argv)
    config = json.loads(Path(args.story).read_text(encoding="utf-8"))
    report = analyze_rendered_lipsync(
        args.video, config, sample_fps=args.sample_fps,
        max_lag_seconds=args.max_lag_seconds, min_samples=args.min_samples,
        min_correlation=args.min_correlation,
    )
    serialized = json.dumps(report, ensure_ascii=False, indent=2)
    Path(args.report).write_text(serialized + "\n", encoding="utf-8")
    print(serialized)
    return 0 if report["result"] != "FAIL" else 1


if __name__ == "__main__":
    raise SystemExit(main())
