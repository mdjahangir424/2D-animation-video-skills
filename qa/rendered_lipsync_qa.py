"""Measure decoded mouth-region motion against decoded audio energy.

This is a conservative QA signal for this repository's procedural character renderer.
It uses scene geometry to locate each character's mouth ROI, then inspects actual
decoded MP4 pixels and audio samples. It is not a phoneme aligner or face detector.
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import _paths  # noqa: E402,F401  (adds the project folders)

import argparse
import array
import json
import math
import subprocess
import sys
import tempfile
from pathlib import Path

import cast
from PIL import Image, ImageDraw

PRESET_HEAD = {
    "boy": 0.14, "girl": 0.14, "man": 0.115, "woman": 0.115,
    "elder": 0.117, "teacher": 0.115, "farmer": 0.115, "fisherman": 0.115,
    "bou": 0.115, "dadi": 0.117, "rakhal": 0.14, "kishori": 0.14,
}
PRESET_HEAD.update({key: look["head"] for key, look in cast.LOOKS.items()})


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


def _pixel_visibility_ratio(image: Image.Image, skin_color="#F1C29B") -> float:
    """Measure renderer-character palette coverage inside a decoded mouth ROI.

    Skin pixels plus the renderer's burgundy/pink mouth pixels form a conservative
    actor-pixel mask. The analyzer normalizes this fraction against the strongest
    observed sample for the same speaker, so partial pixel occlusion can be estimated
    without relying only on rectangular foreground bounds.
    """
    from PIL import ImageColor

    rgb = image.convert("RGB")
    try:
        skin = ImageColor.getrgb(skin_color)
    except (ValueError, TypeError):
        skin = ImageColor.getrgb("#F1C29B")
    pixels = list(rgb.getdata())
    if not pixels:
        return 0.0

    def near_skin(pixel):
        return all(abs(int(pixel[channel]) - skin[channel]) <= 30 for channel in range(3))

    actor_pixels = sum(
        1 for pixel in pixels
        if near_skin(pixel)
        or (pixel[0] >= 65 and pixel[0] > pixel[1] * 1.28
            and pixel[0] > pixel[2] * 1.12 and pixel[1] < 190)
    )
    return actor_pixels / len(pixels)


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
    from anatomy import mouth_center
    from body_mechanics import resolve_body_mechanics

    width, height = frame_size
    duration = float((scene or {}).get("duration", 1.0))
    actor = value_at(obj, timestamp, duration)
    size = float(actor.get("size", 180))
    preset = str(actor.get("preset", "boy"))
    head = float(actor.get("head", PRESET_HEAD.get(preset, PRESET_HEAD["boy"])))
    scroll = pan_offset(scene, timestamp) if scene else 0.0
    x = float(actor["x"]) - scroll
    y = float(actor["y"]) + size * mouth_center(preset, head)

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
        profile_offset = mechanics["lean"] * 1.4 + head * 0.74
        x += facing * size * profile_offset * turn_scale

    scale = 1.0
    if scene:
        view = shot_view(scene, frame_size, timestamp, scroll)
        if view:
            left, top, zoom = view
            x, y, scale = (x - left) * zoom, (y - top) * zoom, scale * zoom

        camera = scene.get("camera") or {}
        if camera and not view:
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



def _occlusion_visibility(scene: dict, speaker_index: int, timestamp: float,
                          frame_size: tuple[int, int], roi: tuple[int, int, int, int],
                          font_path=None):
    """Estimate mouth-ROI visibility after later-drawn foreground objects."""
    from render import pan_offset, shot_view, value_at, ease
    width, height = frame_size
    left, top, right, bottom = roi
    roi_width, roi_height = right-left, bottom-top
    if roi_width <= 0 or roi_height <= 0:
        return {"visibility": 0.0, "occluders": [], "unmodelled": []}
    mask = Image.new("L", (roi_width, roi_height), 0)
    draw = ImageDraw.Draw(mask)
    duration = float(scene.get("duration", 1.0))
    scroll = pan_offset(scene, timestamp)
    view = shot_view(scene, frame_size, timestamp, scroll)
    camera = scene.get("camera") or {}
    occluders, unmodelled = [], []
    # Text and speech bubbles are composited above every actor, independent
    # of their position in the scene object list.
    for index, original in enumerate(scene.get("objects", [])):
        kind = original.get("type")
        if kind in ("text", "bubble"):
            bounds = _text_overlay_bounds(original, timestamp, frame_size, scene, font_path)
            if bounds:
                x0, y0, x1, y1 = bounds
                draw.rectangle((round(x0-left), round(y0-top),
                                round(x1-left), round(y1-top)), fill=255)
                occluders.append(str(original.get("name") or f"{kind}_{index}"))
            continue
        if index <= speaker_index:
            continue
        if kind not in ("person", "animal", "rect", "circle", "image", "prop"):
            continue
        obj = value_at(original, timestamp, duration)
        x, y = float(obj.get("x", 0))-scroll, float(obj.get("y", 0))
        scale = 1.0
        if view:
            vl, vt, zoom = view
            x, y, scale = (x-vl)*zoom, (y-vt)*zoom, zoom
        elif camera:
            start, end = float(camera.get("start", 0)), float(camera.get("end", duration))
            p = ease((timestamp-start)/max(end-start, 1e-6), camera.get("easing", "smooth"))
            origin, target = camera.get("from", {}), camera.get("to", {})
            ox, oy = float(origin.get("x", 0)), float(origin.get("y", 0))
            tx, ty = float(target.get("x", ox)), float(target.get("y", oy))
            z0 = float(origin.get("zoom", 1))
            z1 = float(target.get("zoom", origin.get("zoom", 1)))
            zoom = z0+(z1-z0)*p
            cx, cy = width/2+ox+(tx-ox)*p, height/2+oy+(ty-oy)*p
            x, y, scale = (x-cx)*zoom+width/2, (y-cy)*zoom+height/2, zoom
        if kind == "person":
            size = float(obj.get("size", 180))*scale
            bounds, shape = (x-.6*size, y-1.2*size, x+.6*size, y+.08*size), "rect"
        elif kind == "animal":
            size = float(obj.get("size", 160))*scale
            bounds, shape = (x-.7*size, y-.9*size, x+.7*size, y+.1*size), "rect"
        elif kind in ("rect", "image"):
            w, h = float(obj.get("w", 0))*scale, float(obj.get("h", 0))*scale
            bounds, shape = (x-w/2, y-h/2, x+w/2, y+h/2), "rect"
        elif kind == "circle":
            radius = float(obj.get("r", 0))*scale
            bounds, shape = (x-radius, y-radius, x+radius, y+radius), "ellipse"
        else:
            size = float(obj.get("size", 200))*scale*.65
            bounds, shape = (x-size, y-size, x+size, y+size), "rect"
        x0, y0, x1, y1 = bounds
        box = (round(x0-left), round(y0-top), round(x1-left), round(y1-top))
        (draw.ellipse if shape == "ellipse" else draw.rectangle)(box, fill=255)
        label = obj.get("speaker_id") or obj.get("character_id") or obj.get("name") or f"object_{index}"
        occluders.append(str(label))
    caption_bounds = _caption_overlay_bounds(scene, timestamp, frame_size, font_path)
    if caption_bounds:
        x0, y0, x1, y1 = caption_bounds
        draw.rectangle((round(x0-left), round(y0-top),
                        round(x1-left), round(y1-top)), fill=255)
        occluders.append("active_caption")
    histogram = mask.histogram()
    covered = sum(histogram[1:])
    return {
        "visibility": round(max(0.0, 1.0-covered/(roi_width*roi_height)), 4),
        "occluders": sorted(set(occluders)),
        "unmodelled": unmodelled,
    }


def _text_overlay_bounds(obj: dict, timestamp: float, frame_size: tuple[int, int],
                         scene: dict, font_path=None):
    """Return conservative screen-space bounds for renderer text and speech bubbles."""
    from render import load_font, wrap_text, shot_view, pan_offset, ease
    width, height = frame_size
    kind = obj.get("type")
    x, y = float(obj.get("x", 0)), float(obj.get("y", 0))
    if float(obj.get("opacity", 1.0)) <= 0:
        return None
    if kind == "text":
        size = max(1, int(obj.get("size", 40)))
        font = load_font(obj.get("font", font_path), size, obj.get("weight", "SemiBold"))
        text = str(obj.get("text", ""))
        probe = ImageDraw.Draw(Image.new("L", (1, 1)))
        if obj.get("max_width"):
            text = wrap_text(probe, text, font, obj["max_width"])
        reveal = float(obj.get("typewriter", 0))
        if reveal > 0:
            words = text.split(" ")
            text = " ".join(words[:max(1, math.ceil(len(words) * min(1.0, timestamp / reveal)))])
        box = probe.multiline_textbbox(
            (0, 0), text, font=font, anchor=obj.get("anchor", "mm"),
            align=obj.get("align", "center"), spacing=obj.get("spacing", 8),
            stroke_width=int(obj.get("stroke", 0)),
        )
        bounds = (x + box[0], y + box[1], x + box[2], y + box[3])
    elif kind == "bubble":
        show, hide = float(obj.get("show", 0)), float(obj.get("hide", scene.get("duration", 1)))
        if not show <= timestamp < hide:
            return None
        size = max(1, int(obj.get("size", min(width, height) * 0.04)))
        font = load_font(obj.get("font", font_path), size, "SemiBold")
        probe = ImageDraw.Draw(Image.new("L", (1, 1)))
        text = wrap_text(probe, str(obj.get("text", "")), font, obj.get("max_width", width * 0.6))
        box = probe.multiline_textbbox((0, 0), text, font=font, spacing=8, align="center")
        pop = ease((timestamp - show) / 0.22, "ease_out")
        half_w = ((box[2] - box[0]) / 2 + size * 0.8) * pop
        half_h = ((box[3] - box[1]) / 2 + size * 0.7) * pop
        bounds = (x - half_w, y - half_h, x + half_w, y + half_h)
        if "tail_x" in obj:
            tx, ty = float(obj["tail_x"]), float(obj.get("tail_y", y + half_h * 2))
            bounds = (min(bounds[0], tx), min(bounds[1], ty),
                      max(bounds[2], tx), max(bounds[3], ty))
    else:
        return None

    # Scene titles follow shot reframing or camera motion, but not scene pan.
    view = shot_view(scene, frame_size, timestamp, pan_offset(scene, timestamp))
    if view:
        left, top, zoom = view
        bounds = tuple((v - (left if i % 2 == 0 else top)) * zoom
                       for i, v in enumerate(bounds))
    else:
        camera = scene.get("camera") or {}
        if camera:
            start, end = float(camera.get("start", 0)), float(camera.get("end", scene.get("duration", 1)))
            progress = ease((timestamp - start) / max(end - start, 1e-6),
                            camera.get("easing", "smooth"))
            origin, target = camera.get("from", {}), camera.get("to", {})
            ox, oy = float(origin.get("x", 0)), float(origin.get("y", 0))
            tx, ty = float(target.get("x", ox)), float(target.get("y", oy))
            z0, z1 = float(origin.get("zoom", 1)), float(target.get("zoom", origin.get("zoom", 1)))
            zoom = z0 + (z1 - z0) * progress
            cx, cy = width / 2 + ox + (tx - ox) * progress, height / 2 + oy + (ty - oy) * progress
            x0, y0, x1, y1 = bounds
            bounds = ((x0-cx)*zoom+width/2, (y0-cy)*zoom+height/2,
                      (x1-cx)*zoom+width/2, (y1-cy)*zoom+height/2)
    return bounds


def _caption_overlay_bounds(scene: dict, timestamp: float, frame_size: tuple[int, int],
                            font_path=None):
    """Match the renderer's active subtitle-bar bounds; captions ignore camera moves."""
    from render import load_font, wrap_text, caption_at_top
    caption = next((c for c in scene.get("captions", [])
                    if float(c["start"]) <= timestamp < float(c["end"])), None)
    if not caption:
        return None
    width, height = frame_size
    size = int(min(width, height) * 0.05)
    font = load_font(font_path, size, "Bold")
    probe = ImageDraw.Draw(Image.new("L", (1, 1)))
    lines = [line.split() for line in wrap_text(probe, caption["text"], font, width * 0.84).split("\n")]
    step = size * 1.5
    top = height * 0.05 if caption_at_top(scene, frame_size, timestamp) else (
        height * (0.90 if height < width else 0.86) - step * len(lines) / 2
    )
    space = probe.textlength(" ", font=font)
    widths = [sum(probe.textlength(word, font=font) for word in line)
              + space * (len(line) - 1) for line in lines]
    half = max(widths, default=0) / 2 + size * 0.6
    return (width / 2 - half, top - size * 0.3,
            width / 2 + half, top + step * len(lines) + size * 0.2)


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



def _mouth_motion_stability_diagnostics(mouth_activity, timestamps=None, *,
                                          mouth_floor=0.002,
                                          mouth_relative_threshold=0.20,
                                          min_samples=6,
                                          max_stuck_run_seconds=0.75,
                                          max_transition_rate=0.75):
    """Flag prolonged or rapidly alternating decoded mouth states.

    This is a thresholded temporal diagnostic over visibility-normalized mouth
    pixel activity. It does not infer phonemes or prescribe animation changes.
    """
    if len(mouth_activity) < 3:
        raise ValueError("At least three mouth samples are required.")
    if timestamps is not None and len(timestamps) != len(mouth_activity):
        raise ValueError("Mouth samples and timestamps must have equal lengths.")
    settings = (mouth_floor, mouth_relative_threshold,
                max_stuck_run_seconds, max_transition_rate)
    if any(not math.isfinite(float(value)) for value in settings):
        raise ValueError("Stability settings must be finite.")
    if mouth_floor < 0 or mouth_relative_threshold < 0:
        raise ValueError("Mouth thresholds must be non-negative.")
    if max_stuck_run_seconds <= 0 or not 0 <= max_transition_rate <= 1:
        raise ValueError("Run duration must be positive and transition rate must be between 0 and 1.")
    if min_samples < 3:
        raise ValueError("min_samples must be at least three.")

    values = [float(value) for value in mouth_activity]
    if any(not math.isfinite(value) or value < 0 for value in values):
        raise ValueError("Mouth activity samples must be finite and non-negative.")
    if timestamps is None:
        times = [index / 12.0 for index in range(len(values))]
    else:
        times = [float(value) for value in timestamps]
        if any(not math.isfinite(value) for value in times):
            raise ValueError("Timestamps must be finite and strictly increasing.")
        if any(right <= left for left, right in zip(times, times[1:])):
            raise ValueError("Timestamps must be finite and strictly increasing.")

    threshold = max(
        float(mouth_floor),
        min(values) + (max(values) - min(values)) * float(mouth_relative_threshold),
    )
    states = [value >= threshold for value in values]
    transitions = sum(left != right for left, right in zip(states, states[1:]))
    transition_rate = transitions / max(1, len(states) - 1)
    intervals = [right - left for left, right in zip(times, times[1:])]
    sample_interval = sorted(intervals)[len(intervals) // 2] if intervals else 1 / 12
    runs = []
    run_start = 0
    for index in range(1, len(states) + 1):
        if index == len(states) or states[index] != states[run_start]:
            duration = times[index - 1] - times[run_start] + sample_interval
            runs.append({"state": states[run_start], "duration": duration,
                         "samples": index - run_start})
            run_start = index

    longest_open = max((run["duration"] for run in runs if run["state"]), default=0.0)
    longest_closed = max((run["duration"] for run in runs if not run["state"]), default=0.0)
    if len(values) < min_samples:
        status = "INSUFFICIENT_SAMPLES"
    elif longest_open >= max_stuck_run_seconds and longest_closed >= max_stuck_run_seconds:
        status = "PROLONGED_MOUTH_STATE_REVIEW"
    elif longest_open >= max_stuck_run_seconds:
        status = "STUCK_OPEN_REVIEW"
    elif longest_closed >= max_stuck_run_seconds:
        status = "STUCK_CLOSED_REVIEW"
    elif transition_rate > max_transition_rate:
        status = "RAPID_FLICKER_REVIEW"
    else:
        status = "TEMPORAL_PATTERN_OBSERVED"

    return {
        "status": status,
        "method": "thresholded_visibility_normalized_mouth_activity_run_length_and_transition_rate",
        "sample_count": len(values),
        "mouth_activity_threshold": round(threshold, 6),
        "mouth_open_sample_count": sum(states),
        "mouth_closed_sample_count": len(states) - sum(states),
        "transition_count": transitions,
        "transition_rate": round(transition_rate, 4),
        "longest_open_run_seconds": round(longest_open, 4),
        "longest_closed_run_seconds": round(longest_closed, 4),
        "max_stuck_run_seconds": float(max_stuck_run_seconds),
        "max_transition_rate": float(max_transition_rate),
    }


def _speech_activity_diagnostics(mouth_activity, audio_rms, *,
                                 audio_floor=0.008, mouth_floor=0.002,
                                 audio_relative_threshold=0.12,
                                 mouth_relative_threshold=0.20,
                                 min_class_samples=3):
    """Compare visible mouth activity during voiced and quiet in-dialogue windows.

    Audio RMS is only a conservative energy proxy, not a voice-activity detector.
    Mouth activity is the decoded burgundy/pink pixel ratio after visibility
    normalization. The function is deterministic and does not modify either signal.
    """
    if len(mouth_activity) != len(audio_rms):
        raise ValueError("Mouth and audio arrays must have equal lengths.")
    if len(mouth_activity) < 3:
        raise ValueError("At least three paired samples are required.")
    settings = (audio_floor, mouth_floor, audio_relative_threshold,
                mouth_relative_threshold)
    if any(not math.isfinite(float(value)) or float(value) < 0 for value in settings):
        raise ValueError("Activity thresholds must be finite and non-negative.")
    if min_class_samples < 1:
        raise ValueError("min_class_samples must be positive.")
    mouth = [float(value) for value in mouth_activity]
    audio = [float(value) for value in audio_rms]
    if any(not math.isfinite(value) or value < 0 for value in mouth + audio):
        raise ValueError("Activity samples must be finite and non-negative.")

    audio_threshold = max(float(audio_floor), max(audio) * float(audio_relative_threshold))
    mouth_threshold = max(
        float(mouth_floor),
        min(mouth) + (max(mouth) - min(mouth)) * float(mouth_relative_threshold),
    )
    voiced = [i for i, value in enumerate(audio) if value >= audio_threshold]
    quiet = [i for i, value in enumerate(audio) if value < audio_threshold]
    mouth_open = [value >= mouth_threshold for value in mouth]

    def rate(indices):
        return (sum(1 for index in indices if mouth_open[index]) / len(indices)
                if indices else None)

    voiced_rate, quiet_rate = rate(voiced), rate(quiet)
    if len(voiced) < min_class_samples:
        status = "INSUFFICIENT_VOICED_SAMPLES"
    elif len(quiet) < min_class_samples:
        status = "INSUFFICIENT_QUIET_SAMPLES"
    elif voiced_rate >= 0.5 and quiet_rate <= 0.5:
        status = "ACTIVITY_CONTRAST_OBSERVED"
    else:
        status = "ACTIVITY_MISMATCH_REVIEW"
    return {
        "status": status,
        "method": "adaptive_audio_rms_threshold_vs_visibility_normalized_mouth_pixel_activity",
        "sample_count": len(mouth),
        "voiced_sample_count": len(voiced),
        "quiet_sample_count": len(quiet),
        "audio_rms_threshold": round(audio_threshold, 6),
        "mouth_activity_threshold": round(mouth_threshold, 6),
        "mouth_active_rate_during_voiced_audio": (
            round(voiced_rate, 4) if voiced_rate is not None else None
        ),
        "mouth_active_rate_during_quiet_audio": (
            round(quiet_rate, 4) if quiet_rate is not None else None
        ),
        "missed_mouth_activity_rate_during_voiced_audio": (
            round(1.0 - voiced_rate, 4) if voiced_rate is not None else None
        ),
        "unnecessary_mouth_activity_rate_during_quiet_audio": (
            round(quiet_rate, 4) if quiet_rate is not None else None
        ),
    }


def _turn_taking_diagnostics(speaking_mouth, non_speaking_mouth, *,
                             mouth_floor=0.002,
                             mouth_relative_threshold=0.20,
                             max_off_turn_activity_rate=0.25,
                             min_class_samples=3,
                             has_speaking_intervals=True):
    """Flag decoded mouth activity outside the character's authored dialogue turns."""
    if not isinstance(speaking_mouth, (list, tuple)) or not isinstance(non_speaking_mouth, (list, tuple)):
        raise ValueError("Speaking and non-speaking mouth samples must be arrays.")
    settings = (mouth_floor, mouth_relative_threshold, max_off_turn_activity_rate)
    if any(not math.isfinite(float(value)) for value in settings):
        raise ValueError("Turn-taking settings must be finite.")
    if mouth_floor < 0 or mouth_relative_threshold < 0:
        raise ValueError("Mouth thresholds must be non-negative.")
    if not 0 <= max_off_turn_activity_rate <= 1 or min_class_samples < 1:
        raise ValueError("Off-turn rate must be between 0 and 1 and minimum samples must be positive.")
    speaking = [float(value) for value in speaking_mouth]
    non_speaking = [float(value) for value in non_speaking_mouth]
    if any(not math.isfinite(value) or value < 0 for value in speaking + non_speaking):
        raise ValueError("Mouth activity samples must be finite and non-negative.")
    result = {
        "method": "visibility_normalized_decoded_mouth_activity_inside_vs_outside_authored_speaking_intervals",
        "speaking_sample_count": len(speaking),
        "non_speaking_sample_count": len(non_speaking),
        "mouth_activity_threshold": None,
        "mouth_active_rate_during_speaking": None,
        "mouth_active_rate_outside_speaking": None,
        "max_off_turn_activity_rate": float(max_off_turn_activity_rate),
    }
    if not has_speaking_intervals:
        result["status"] = "NO_SPEAKING_INTERVALS"
        return result
    if len(speaking) < min_class_samples or len(non_speaking) < min_class_samples:
        result["status"] = "INSUFFICIENT_TURN_SAMPLES"
        return result
    combined = speaking + non_speaking
    threshold = max(float(mouth_floor), max(combined) *
                    float(mouth_relative_threshold))
    speaking_rate = sum(value >= threshold for value in speaking) / len(speaking)
    off_turn_rate = sum(value >= threshold for value in non_speaking) / len(non_speaking)
    result.update({
        "mouth_activity_threshold": round(threshold, 6),
        "mouth_active_rate_during_speaking": round(speaking_rate, 4),
        "mouth_active_rate_outside_speaking": round(off_turn_rate, 4),
        "status": ("OFF_TURN_MOUTH_ACTIVITY_REVIEW"
                   if off_turn_rate > max_off_turn_activity_rate and speaking_rate >= 0.5
                   else "TURN_PATTERN_OBSERVED"),
    })
    return result



def _phoneme_activity_diagnostics(expected_open_mouth, expected_closed_mouth, *,
                                  mouth_floor=0.002,
                                  mouth_relative_threshold=0.20,
                                  max_closed_class_activity_rate=0.25,
                                  min_class_samples=3,
                                  has_phoneme_timeline=True):
    """Compare decoded mouth activity with open-vs-closed phoneme viseme classes."""
    if (not isinstance(expected_open_mouth, (list, tuple))
            or not isinstance(expected_closed_mouth, (list, tuple))):
        raise ValueError("Expected-open and expected-closed mouth samples must be arrays.")
    settings = (mouth_floor, mouth_relative_threshold, max_closed_class_activity_rate)
    if any(not math.isfinite(float(value)) for value in settings):
        raise ValueError("Phoneme activity settings must be finite.")
    if mouth_floor < 0 or mouth_relative_threshold < 0:
        raise ValueError("Mouth thresholds must be non-negative.")
    if not 0 <= max_closed_class_activity_rate <= 1 or min_class_samples < 1:
        raise ValueError("Closed-class activity rate must be between 0 and 1 and minimum samples must be positive.")
    opened = [float(value) for value in expected_open_mouth]
    closed = [float(value) for value in expected_closed_mouth]
    if any(not math.isfinite(value) or value < 0 for value in opened + closed):
        raise ValueError("Mouth activity samples must be finite and non-negative.")
    result = {
        "method": "decoded_mouth_pixel_activity_vs_authored_open_and_closed_viseme_classes",
        "expected_open_sample_count": len(opened),
        "expected_closed_sample_count": len(closed),
        "mouth_activity_threshold": None,
        "mouth_active_rate_during_open_visemes": None,
        "mouth_active_rate_during_closed_visemes": None,
        "max_closed_viseme_activity_rate": float(max_closed_class_activity_rate),
    }
    if not has_phoneme_timeline:
        result["status"] = "NO_PHONEME_TIMELINE"
        return result
    if len(opened) < min_class_samples or len(closed) < min_class_samples:
        result["status"] = "INSUFFICIENT_PHONEME_SAMPLES"
        return result
    combined = opened + closed
    threshold = max(float(mouth_floor), max(combined) * float(mouth_relative_threshold))
    open_rate = sum(value >= threshold for value in opened) / len(opened)
    closed_rate = sum(value >= threshold for value in closed) / len(closed)
    result.update({
        "mouth_activity_threshold": round(threshold, 6),
        "mouth_active_rate_during_open_visemes": round(open_rate, 4),
        "mouth_active_rate_during_closed_visemes": round(closed_rate, 4),
        "status": ("PHONEME_ACTIVITY_MISMATCH_REVIEW"
                   if open_rate < 0.5 or closed_rate > max_closed_class_activity_rate
                   else "PHONEME_ACTIVITY_PATTERN_OBSERVED"),
    })
    return result


def _turn_taking_threshold_sensitivity(speaking_mouth, non_speaking_mouth, *,
                                       mouth_floor=0.002,
                                       threshold_factors=(0.10, 0.20, 0.30, 0.40),
                                       max_off_turn_activity_rate=0.25,
                                       min_class_samples=3,
                                       has_speaking_intervals=True):
    """Check whether the turn-taking classification survives threshold variation.

    This reports heuristic stability only; it does not improve the underlying
    renderer-palette segmentation or establish perceptual lip-sync correctness.
    """
    if not isinstance(speaking_mouth, (list, tuple)) or not isinstance(non_speaking_mouth, (list, tuple)):
        raise ValueError("Speaking and non-speaking mouth samples must be arrays.")
    factors = [float(value) for value in threshold_factors]
    settings = [float(mouth_floor), float(max_off_turn_activity_rate), *factors]
    if any(not math.isfinite(value) for value in settings):
        raise ValueError("Sensitivity settings must be finite.")
    if mouth_floor < 0 or any(value < 0 for value in factors):
        raise ValueError("Mouth thresholds must be non-negative.")
    if not 0 <= max_off_turn_activity_rate <= 1 or min_class_samples < 1:
        raise ValueError("Off-turn rate must be between 0 and 1 and minimum samples must be positive.")
    if not factors:
        raise ValueError("At least one threshold factor is required.")
    speaking = [float(value) for value in speaking_mouth]
    non_speaking = [float(value) for value in non_speaking_mouth]
    if any(not math.isfinite(value) or value < 0 for value in speaking + non_speaking):
        raise ValueError("Mouth activity samples must be finite and non-negative.")
    result = {
        "method": "turn_taking_classification_across_relative_mouth_threshold_sweep",
        "threshold_factors": factors,
        "max_off_turn_activity_rate": float(max_off_turn_activity_rate),
        "evaluations": [],
    }
    if not has_speaking_intervals:
        result["status"] = "NO_SPEAKING_INTERVALS"
        return result
    if len(speaking) < min_class_samples or len(non_speaking) < min_class_samples:
        result["status"] = "INSUFFICIENT_TURN_SAMPLES"
        return result

    combined = speaking + non_speaking
    peak = max(combined)
    statuses = []
    for factor in factors:
        threshold = max(float(mouth_floor), peak * factor)
        speaking_rate = sum(value >= threshold for value in speaking) / len(speaking)
        off_turn_rate = sum(value >= threshold for value in non_speaking) / len(non_speaking)
        classification = (
            "OFF_TURN_MOUTH_ACTIVITY_REVIEW"
            if off_turn_rate > max_off_turn_activity_rate and speaking_rate >= 0.5
            else "TURN_PATTERN_OBSERVED"
        )
        statuses.append(classification)
        result["evaluations"].append({
            "relative_threshold_factor": factor,
            "mouth_activity_threshold": round(threshold, 6),
            "mouth_active_rate_during_speaking": round(speaking_rate, 4),
            "mouth_active_rate_outside_speaking": round(off_turn_rate, 4),
            "classification": classification,
        })
    result["distinct_classification_count"] = len(set(statuses))
    result["status"] = (
        "THRESHOLD_SENSITIVE_REVIEW" if len(set(statuses)) > 1
        else "THRESHOLD_ROBUST"
    )
    return result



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
                        "Camera/shot and renderer head-motion transforms are projected into per-frame mouth ROIs; foreground visibility uses conservative geometry."
                    )
                for object_index, obj in enumerate(scene.get("objects", [])):
                    if obj.get("type") != "person" or not (obj.get("lip_sync") or obj.get("phonemes")):
                        continue
                    speaker = str(obj.get("speaker_id") or obj.get("character_id") or obj.get("name") or "unnamed")
                    key = (speaker, scene_start, scene_end)
                    actors[key] = (obj, scene_start, scene_end, object_index)
            for (speaker, scene_start, scene_end), (obj, _, _, object_index) in actors.items():
                speaking = obj.get("speaking") or []
                if not speaking:
                    report["warnings"].append(
                        f"{speaker}: no speaking intervals; correlation uses the full scene window."
                    )
                values, levels, times = [], [], []
                visibility_values, geometric_visibility_values = [], []
                occluders_seen, unmodelled_seen = set(), set()
                sample_candidates = []
                turn_sample_candidates = []
                phoneme_sample_candidates = []
                viseme_shape_samples = []
                viseme_transition_samples = []
                phonemes = obj.get("phonemes") or []
                if phonemes:
                    from lip_sync import viseme_at
                occluded_samples = 0
                with Image.open(frame_paths[0]) as first:
                    frame_size = first.size
                for index in range(frame_count):
                    timestamp = index / rate
                    if not scene_start <= timestamp < scene_end:
                        continue
                    local_time = timestamp - scene_start
                    in_speaking_interval = bool(speaking) and any(
                        float(a) <= local_time <= float(b) for a, b in speaking
                    )
                    roi = _mouth_roi(obj, frame_size, scene, local_time)
                    if roi is None:
                        continue
                    visibility = _occlusion_visibility(scene, object_index, local_time, frame_size, roi, story_config.get("font"))
                    visible_fraction = visibility["visibility"]
                    geometric_visibility_values.append(visible_fraction)
                    occluders_seen.update(visibility["occluders"])
                    unmodelled_seen.update(item["type"] for item in visibility["unmodelled"])
                    with Image.open(frame_paths[index]) as frame:
                        crop = frame.crop(roi)
                        raw_activity = _mouth_pixel_ratio(crop)
                        if phonemes:
                            from viseme_shape_qa import mouth_shape_features
                            expected_pose = viseme_at(local_time, phonemes).get("viseme", "REST")
                            shape_features = mouth_shape_features(crop)
                            pixel_ratio = _pixel_visibility_ratio(crop, obj.get("skin", "#F1C29B"))
                            viseme_shape_samples.append((expected_pose, shape_features,
                                                         visible_fraction, pixel_ratio))
                            viseme_transition_samples.append((
                                round(timestamp, 4), expected_pose, shape_features,
                                min(visible_fraction, pixel_ratio)))
                        actor_pixel_ratio = _pixel_visibility_ratio(
                            crop, obj.get("skin", "#F1C29B")
                        )
                    turn_sample_candidates.append((
                        raw_activity, round(timestamp, 4), visible_fraction,
                        actor_pixel_ratio, in_speaking_interval,
                    ))
                    if phonemes:
                        expected_viseme = viseme_at(local_time, phonemes).get("viseme", "REST")
                        phoneme_sample_candidates.append((
                            raw_activity, visible_fraction, actor_pixel_ratio,
                            expected_viseme not in ("REST", "MBP"),
                        ))
                    if speaking and not in_speaking_interval:
                        continue
                    sample_candidates.append((
                        raw_activity, audio[index], round(timestamp, 4),
                        visible_fraction, actor_pixel_ratio,
                    ))
                pixel_reference = max(
                    (item[4] for item in sample_candidates), default=0.0
                )
                for raw_activity, audio_level, sample_time, geometric_visibility, pixel_ratio in sample_candidates:
                    pixel_visibility = (
                        min(1.0, pixel_ratio / pixel_reference)
                        if pixel_reference > 1e-9 else 0.0
                    )
                    effective_visibility = min(geometric_visibility, pixel_visibility)
                    visibility_values.append(effective_visibility)
                    if effective_visibility < 0.35:
                        occluded_samples += 1
                        continue
                    values.append(min(1.0, raw_activity / max(effective_visibility, 1e-6)))
                    levels.append(audio_level)
                    times.append(sample_time)
                turn_pixel_reference = max(
                    (item[3] for item in turn_sample_candidates), default=0.0
                )
                turn_speaking_values, turn_non_speaking_values = [], []
                for raw_activity, _, geometric_visibility, pixel_ratio, in_turn in turn_sample_candidates:
                    pixel_visibility = (
                        min(1.0, pixel_ratio / turn_pixel_reference)
                        if turn_pixel_reference > 1e-9 else 0.0
                    )
                    effective_visibility = min(geometric_visibility, pixel_visibility)
                    if effective_visibility < 0.35:
                        continue
                    normalized_activity = min(1.0, raw_activity / max(effective_visibility, 1e-6))
                    (turn_speaking_values if in_turn else turn_non_speaking_values).append(normalized_activity)
                turn_diagnostics = _turn_taking_diagnostics(
                    turn_speaking_values, turn_non_speaking_values,
                    has_speaking_intervals=bool(speaking),
                )
                turn_sensitivity = _turn_taking_threshold_sensitivity(
                    turn_speaking_values, turn_non_speaking_values,
                    has_speaking_intervals=bool(speaking),
                )
                turn_diagnostics["threshold_sensitivity"] = turn_sensitivity
                if turn_sensitivity["status"] == "THRESHOLD_SENSITIVE_REVIEW":
                    report["warnings"].append(
                        f"{speaker}: turn-taking classification changes across the configured "
                        "mouth-activity threshold sweep; inspect the decoded samples."
                    )
                if turn_diagnostics["status"] == "OFF_TURN_MOUTH_ACTIVITY_REVIEW":
                    report["warnings"].append(
                        f"{speaker}: decoded mouth activity outside authored speaking intervals exceeds "
                        f"{turn_diagnostics['max_off_turn_activity_rate']:.2f}; inspect the turn timing."
                    )
                phoneme_pixel_reference = max(
                    (item[2] for item in phoneme_sample_candidates), default=0.0
                )
                phoneme_open_values, phoneme_closed_values = [], []
                for raw_activity, geometric_visibility, pixel_ratio, expected_open in phoneme_sample_candidates:
                    pixel_visibility = (
                        min(1.0, pixel_ratio / phoneme_pixel_reference)
                        if phoneme_pixel_reference > 1e-9 else 0.0
                    )
                    effective_visibility = min(geometric_visibility, pixel_visibility)
                    if effective_visibility < 0.35:
                        continue
                    normalized_activity = min(1.0, raw_activity / max(effective_visibility, 1e-6))
                    (phoneme_open_values if expected_open else phoneme_closed_values).append(
                        normalized_activity
                    )
                phoneme_diagnostics = _phoneme_activity_diagnostics(
                    phoneme_open_values, phoneme_closed_values,
                    has_phoneme_timeline=bool(phonemes),
                )
                if phoneme_diagnostics["status"] == "PHONEME_ACTIVITY_MISMATCH_REVIEW":
                    report["warnings"].append(
                        f"{speaker}: decoded mouth activity does not contrast sufficiently between "
                        "authored open and closed viseme classes; inspect phoneme timing and mouth motion."
                    )
                from viseme_shape_qa import viseme_shape_diagnostics
                shape_reference = max((item[3] for item in viseme_shape_samples), default=0.0)
                visible_shapes = []
                for expected_pose, features, geometric_visibility, pixel_ratio in viseme_shape_samples:
                    pixel_visibility = min(1.0, pixel_ratio / shape_reference) if shape_reference > 1e-9 else 0.0
                    if min(geometric_visibility, pixel_visibility) >= 0.35 and features is not None:
                        visible_shapes.append((expected_pose, features))
                shape_diagnostics = viseme_shape_diagnostics(
                    visible_shapes, has_phoneme_timeline=bool(phonemes))
                if shape_diagnostics["status"] == "VISEME_SHAPE_MISMATCH_REVIEW":
                    report["warnings"].append(
                        f"{speaker}: decoded mouth width/height differs from authored viseme geometry; review pose, ROI and palette.")
                from viseme_shape_qa import viseme_transition_diagnostics
                transition_diagnostics = viseme_transition_diagnostics(
                    viseme_transition_samples, has_phoneme_timeline=bool(phonemes))
                if transition_diagnostics["status"] == "VISEME_TRANSITION_CHANGE_REVIEW":
                    report["warnings"].append(
                        f"{speaker}: decoded mouth geometry changes weakly across authored viseme transitions; review timing, ROI and palette.")
                from viseme_shape_qa import viseme_class_diagnostics, viseme_response_timing_diagnostics
                response_timing_diagnostics = viseme_response_timing_diagnostics(
                    viseme_transition_samples, has_phoneme_timeline=bool(phonemes))
                from viseme_shape_qa import viseme_hold_stability_diagnostics
                hold_stability_diagnostics = viseme_hold_stability_diagnostics(
                    viseme_transition_samples, has_phoneme_timeline=bool(phonemes))
                if hold_stability_diagnostics["status"] == "VISEME_HOLD_STABILITY_REVIEW":
                    report["warnings"].append(
                        f"{speaker}: decoded mouth geometry drifted during one or more authored viseme holds; inspect pose, ROI and visibility.")
                if response_timing_diagnostics["status"] == "VISEME_RESPONSE_TIMING_REVIEW":
                    report["warnings"].append(
                        f"{speaker}: decoded mouth shape did not consistently respond to authored viseme changes within the configured window; inspect timing and pose.")
                class_diagnostics = viseme_class_diagnostics(
                    visible_shapes, has_phoneme_timeline=bool(phonemes))
                if class_diagnostics["status"] == "VISEME_CLASS_SHAPE_REVIEW":
                    report["warnings"].append(
                        f"{speaker}: one or more authored viseme classes have weak decoded shape agreement; inspect per-class results.")
                occlusion_summary = {
                    "minimum_visibility": min(visibility_values) if visibility_values else None,
                    "mean_visibility": round(sum(visibility_values) / len(visibility_values), 4) if visibility_values else None,
                    "minimum_geometric_visibility": min(geometric_visibility_values) if geometric_visibility_values else None,
                    "mean_geometric_visibility": round(sum(geometric_visibility_values) / len(geometric_visibility_values), 4) if geometric_visibility_values else None,
                    "pixel_visibility_method": "renderer_skin_and_mouth_palette_coverage_normalized_to_scene_peak",
                    "pixel_reference_coverage": round(pixel_reference, 6),
                    "sample_count": len(visibility_values),
                    "excluded_samples": occluded_samples,
                    "occluders": sorted(occluders_seen),
                    "unmodelled_overlay_types": sorted(unmodelled_seen),
                }
                if not values:
                    if visibility_values:
                        report["characters"].append({
                            "speaker_id": speaker, "scene_start_seconds": round(scene_start, 4),
                            "scene_end_seconds": round(scene_end, 4), "sample_count": 0,
                            "best_alignment": None, "status": "OCCLUDED_OR_INSUFFICIENT_VISIBLE_ROI",
                            "occlusion": occlusion_summary,
                            "turn_taking": turn_diagnostics,
                            "phoneme_activity": phoneme_diagnostics,
                            "viseme_shape": shape_diagnostics,
                            "viseme_transition": transition_diagnostics,
                            "viseme_classes": class_diagnostics,
                            "viseme_response_timing": response_timing_diagnostics,
                            "viseme_hold_stability": hold_stability_diagnostics,
                        })
                    report["warnings"].append(f"{speaker}: no sufficiently visible mouth ROI samples remain after occlusion filtering or frame clipping.")
                    continue
                if len(values) < min_samples:
                    report["characters"].append({
                        "speaker_id": speaker, "scene_start_seconds": round(scene_start, 4),
                        "scene_end_seconds": round(scene_end, 4), "sample_count": len(values),
                        "best_alignment": None, "status": "INSUFFICIENT_VISIBLE_SAMPLES",
                        "occlusion": occlusion_summary,
                        "turn_taking": turn_diagnostics,
                        "phoneme_activity": phoneme_diagnostics,
                            "viseme_shape": shape_diagnostics,
                            "viseme_transition": transition_diagnostics,
                            "viseme_classes": class_diagnostics,
                    })
                    report["warnings"].append(
                        f"{speaker}: only {len(values)} visible in-dialogue samples; at least {min_samples} are recommended."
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
                    "occlusion": occlusion_summary,
                    "speech_activity": _speech_activity_diagnostics(values, levels),
                    "temporal_stability": _mouth_motion_stability_diagnostics(values, times),
                    "turn_taking": turn_diagnostics,
                    "phoneme_activity": phoneme_diagnostics,
                    "viseme_shape": shape_diagnostics,
                    "viseme_transition": transition_diagnostics,
                            "viseme_classes": class_diagnostics,
                    "viseme_response_timing": response_timing_diagnostics,
                            "viseme_hold_stability": hold_stability_diagnostics,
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
            "Pixel visibility uses renderer skin and mouth-palette coverage normalized to the strongest sample in each speaker/scene; similarly colored foreground artwork can be mistaken for actor pixels.",
            "Geometric visibility remains a conservative bounds estimate for foreground objects and overlays; exact per-object alpha/silhouette ownership is not reconstructed.",
            "Mouth ROIs follow this renderer's scene geometry, head bob/nod, jump and profile lean; unusual poses can still reduce accuracy.",
            "The mouth-activity mask detects the renderer's burgundy/pink palette; the visibility mask also uses the configured skin color and may not generalize to arbitrary artwork or color themes.",
            "Audio RMS correlation measures activity timing, not phoneme identity, pronunciation, or semantic correctness.",
            "Speech/quiet classification uses adaptive RMS energy thresholds, not a trained voice-activity detector; music, ambience and low-volume speech can affect the split.",
            "A high correlation is not proof of perceptually correct lip-sync; review representative voiced renders with sound.",
            "Temporal stability uses thresholded mouth-pixel runs and transition rates; thresholds can flag intentional held poses or stylized animation for review.",
            "Turn-taking QA compares mouth-pixel activity with authored speaking intervals; intentional idle motion or incomplete timing metadata can trigger review or insufficient-sample statuses.",
            "Phoneme activity QA groups authored visemes into open (excluding REST and MBP) and closed classes; it checks activity contrast, not exact mouth-shape geometry or phonetic correctness."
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
