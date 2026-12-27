"""Professional audio timeline trims, fades and gain automation."""
from __future__ import annotations

import math

TRACKS = ("voice", "music")


def _finite(value, label):
    try:
        number = float(value)
    except (TypeError, ValueError):
        raise ValueError(f"{label} must be a finite number.") from None
    if not math.isfinite(number):
        raise ValueError(f"{label} must be a finite number.")
    return number


def normalize_track(settings: dict | None, duration: float) -> dict:
    """Validate and normalize one track's trim, fades and automation points."""
    duration = _finite(duration, "duration")
    if duration <= 0:
        raise ValueError("duration must be positive.")
    source = dict(settings or {})
    start = _finite(source.get("trim_start", 0), "trim_start")
    end_value = source.get("trim_end")
    end = duration if end_value in (None, "") else _finite(end_value, "trim_end")
    if start < 0 or end <= start:
        raise ValueError("Audio trim end must be greater than its non-negative start.")
    fade_in = _finite(source.get("fade_in", 0), "fade_in")
    fade_out = _finite(source.get("fade_out", 0), "fade_out")
    span = end - start
    if fade_in < 0 or fade_out < 0 or fade_in + fade_out > span:
        raise ValueError("Audio fades must be non-negative and fit inside the trimmed clip.")
    points = source.get("automation", [])
    if not isinstance(points, list):
        raise ValueError("automation must be a list of {at, gain} points.")
    normalized = []
    previous = -1.0
    for point in points:
        if not isinstance(point, dict):
            raise ValueError("Each automation point must be an object.")
        at = _finite(point.get("at"), "automation time")
        gain = _finite(point.get("gain"), "automation gain")
        if at < 0 or at > span or at <= previous or not 0 <= gain <= 2:
            raise ValueError("Automation points must be ordered within the clip; gain must be 0–2.")
        normalized.append({"at": round(at, 3), "gain": round(gain, 4)})
        previous = at
    return {"trim_start": round(start, 3), "trim_end": round(end, 3),
            "fade_in": round(fade_in, 3), "fade_out": round(fade_out, 3),
            "automation": normalized}


def automation_expression(points: list[dict], base_gain: float) -> str:
    """Build an FFmpeg volume expression with linear interpolation between keyframes."""
    base = _finite(base_gain, "base gain")
    if not 0 <= base <= 2:
        raise ValueError("Base gain must be between 0 and 2.")
    expression = f"{float(points[-1]['gain']):.4f}" if points else f"{base:.4f}"
    for left, right in reversed(list(zip(points, points[1:]))):
        t0, t1 = float(left["at"]), float(right["at"])
        g0, g1 = float(left["gain"]), float(right["gain"])
        slope = (g1 - g0) / (t1 - t0)
        line = f"({g0:.4f}+({slope:.6f})*(t-{t0:.3f}))"
        expression = f"if(lt(t\\,{t1:.3f})\\,{line}\\,{expression})"
    if points:
        first = points[0]
        expression = f"if(lt(t\\,{float(first['at']):.3f})\\,{float(first['gain']):.4f}\\,{expression})"
    return expression


def ffmpeg_audio_filter(track: str, config: dict, duration: float) -> str:
    """Return safe FFmpeg filters for a project voice/music input."""
    if track not in TRACKS:
        raise ValueError("Audio track must be voice or music.")
    settings = normalize_track((config.get("audio_timeline") or {}).get(track), duration)
    gain_key = "voice_volume" if track == "voice" else "music_volume"
    default_gain = 1.0 if track == "voice" else 0.18
    gain = _finite(config.get(gain_key, default_gain), gain_key)
    expression = automation_expression(settings["automation"], gain)
    filters = [
        f"atrim=start={settings['trim_start']:.3f}:end={settings['trim_end']:.3f}",
        "asetpts=PTS-STARTPTS",
        f"volume='{expression}':eval=frame",
    ]
    if settings["fade_in"]:
        filters.append(f"afade=t=in:st=0:d={settings['fade_in']:.3f}")
    if settings["fade_out"]:
        fade_start = max(0.0, settings["trim_end"] - settings["trim_start"] - settings["fade_out"])
        filters.append(f"afade=t=out:st={fade_start:.3f}:d={settings['fade_out']:.3f}")
    return ",".join(filters)
