"""Deterministic audio-intelligence helpers for dialogue, noise and scene music.

These are signal-processing heuristics, not a trained AI model. Defaults are
neutral so projects created before NG-20 retain their previous sound.
"""
from __future__ import annotations

import math

DEFAULTS = {
    "enabled": False,
    "dialogue_clarity": False,
    "noise_reduction": False,
    "noise_reduction_strength": 12.0,
    "scene_aware_music": False,
    "music_transition_seconds": 0.8,
    "dialogue_presence_db": 2.0,
    "dialogue_highpass_hz": 80.0,
}


def _finite(value, name):
    try:
        number = float(value)
    except (TypeError, ValueError):
        raise ValueError(f"{name} must be a finite number.") from None
    if not math.isfinite(number):
        raise ValueError(f"{name} must be a finite number.")
    return number


def normalize_settings(settings=None):
    source = dict(settings or {})
    result = dict(DEFAULTS)
    result.update(source)
    result["enabled"] = bool(result["enabled"])
    for key in ("dialogue_clarity", "noise_reduction", "scene_aware_music"):
        result[key] = bool(result[key])
    result["noise_reduction_strength"] = _finite(result["noise_reduction_strength"], "noise_reduction_strength")
    result["music_transition_seconds"] = _finite(result["music_transition_seconds"], "music_transition_seconds")
    result["dialogue_presence_db"] = _finite(result["dialogue_presence_db"], "dialogue_presence_db")
    result["dialogue_highpass_hz"] = _finite(result["dialogue_highpass_hz"], "dialogue_highpass_hz")
    if not 0 <= result["noise_reduction_strength"] <= 30:
        raise ValueError("noise_reduction_strength must be between 0 and 30 dB.")
    if not 0 <= result["music_transition_seconds"] <= 5:
        raise ValueError("music_transition_seconds must be between 0 and 5 seconds.")
    if not -3 <= result["dialogue_presence_db"] <= 6:
        raise ValueError("dialogue_presence_db must be between -3 and 6 dB.")
    if not 40 <= result["dialogue_highpass_hz"] <= 180:
        raise ValueError("dialogue_highpass_hz must be between 40 and 180 Hz.")
    return result


def dialogue_filter(config):
    """Return conservative voice cleanup filters; empty when disabled."""
    settings = normalize_settings((config or {}).get("audio_intelligence"))
    if not settings["enabled"]:
        return ""
    filters = []
    if settings["dialogue_clarity"]:
        filters.extend([
            f"highpass=f={settings['dialogue_highpass_hz']:.1f}",
            "equalizer=f=250:t=q:w=1:g=-1.5",
            f"equalizer=f=3500:t=q:w=1:g={settings['dialogue_presence_db']:.2f}",
            "acompressor=threshold=0.12:ratio=2.2:attack=12:release=140:makeup=1",
        ])
    if settings["noise_reduction"] and settings["noise_reduction_strength"] > 0:
        # FFmpeg afftdn is a broad spectral denoiser; tune conservatively.
        filters.append(f"afftdn=nf=-{settings['noise_reduction_strength']:.1f}:tn=1")
    return ",".join(filters)


def scene_music_filter(config):
    """Create a piecewise-linear music gain envelope from per-scene intensity.

    Each scene may specify music_intensity in [0, 2]. A short linear ramp is
    placed around scene boundaries to avoid abrupt level changes.
    """
    settings = normalize_settings((config or {}).get("audio_intelligence"))
    if not settings["enabled"] or not settings["scene_aware_music"]:
        return "volume=1"
    scenes = (config or {}).get("scenes") or []
    segments = []
    cursor = 0.0
    for scene in scenes:
        if not isinstance(scene, dict):
            continue
        duration = _finite(scene.get("duration", 0), "scene duration")
        if duration <= 0:
            continue
        intensity = _finite(scene.get("music_intensity", 1.0), "music_intensity")
        if not 0 <= intensity <= 2:
            raise ValueError("scene music_intensity must be between 0 and 2.")
        segments.append((cursor, cursor + duration, intensity))
        cursor += duration
    if not segments:
        return "volume=1"
    transition = settings["music_transition_seconds"]
    # Build nested expressions from the final segment backwards.
    expression = f"{segments[-1][2]:.4f}"
    for index in range(len(segments) - 2, -1, -1):
        left_end = segments[index][1]
        left_gain = segments[index][2]
        right_gain = segments[index + 1][2]
        width = min(transition, segments[index][1] - segments[index][0],
                    segments[index + 1][1] - segments[index + 1][0])
        if width <= 0 or abs(left_gain - right_gain) < 1e-9:
            expression = f"if(lt(t\\,{left_end:.3f})\\,{left_gain:.4f}\\,{expression})"
            continue
        start = max(segments[index][0], left_end - width / 2)
        end = min(segments[index + 1][1], left_end + width / 2)
        ramp = f"({left_gain:.4f}+({right_gain-left_gain:.4f})*(t-{start:.3f})/{max(end-start, 0.001):.3f})"
        expression = (
            f"if(lt(t\\,{start:.3f})\\,{left_gain:.4f}\\,"
            f"if(lt(t\\,{end:.3f})\\,{ramp}\\,{expression}))"
        )
    return f"volume='{expression}':eval=frame"


def analyze_audio_balance(config):
    """Return explainable mix observations and conservative next-step suggestions."""
    source = config or {}
    mastering = source.get("audio_mastering") or {}
    intelligence = normalize_settings(source.get("audio_intelligence"))
    has_voice = bool(source.get("audio"))
    has_music = bool(source.get("music"))
    voice_gain = _finite(source.get("voice_volume", 1.0), "voice_volume")
    music_gain = _finite(source.get("music_volume", 0.18), "music_volume")
    findings = []
    if has_voice and has_music:
        ratio = music_gain / max(voice_gain, 0.001)
        if ratio > 0.45:
            findings.append({"level": "review", "code": "music_may_mask_voice",
                             "message": "Music gain is relatively high beside narration; audition dialogue intelligibility.",
                             "recommendation": "Lower music gain or enable voice ducking."})
        else:
            findings.append({"level": "info", "code": "voice_music_mix",
                             "message": "Voice and music tracks are both configured.",
                             "recommendation": "Check the mix on phone speakers and headphones."})
    if has_voice and not intelligence["dialogue_clarity"]:
        findings.append({"level": "tip", "code": "dialogue_clarity_off",
                         "message": "Dialogue enhancement is disabled.",
                         "recommendation": "Try conservative high-pass, presence EQ and compression if speech sounds muddy."})
    if has_voice and not intelligence["noise_reduction"]:
        findings.append({"level": "tip", "code": "noise_reduction_off",
                         "message": "Spectral noise reduction is disabled.",
                         "recommendation": "Enable only when steady background noise is audible; inspect artifacts after processing."})
    if has_music and not intelligence["scene_aware_music"]:
        findings.append({"level": "tip", "code": "scene_music_static",
                         "message": "Music intensity is constant across scenes.",
                         "recommendation": "Set scene music_intensity values and enable scene-aware music for dynamic storytelling."})
    target = mastering.get("target_lufs", -14)
    findings.append({"level": "info", "code": "mastering_target",
                     "message": f"Configured mastering target: {target} LUFS.",
                     "recommendation": "Confirm the delivery platform's loudness and true-peak specification."})
    return {"engine": "deterministic_signal_heuristics", "is_trained_ai": False,
            "findings": findings}


def mastering_recommendation(config):
    """Summarize a conservative mastering review without claiming measured audio."""
    report = analyze_audio_balance(config)
    review = [item for item in report["findings"] if item["level"] == "review"]
    return {"status": "review" if review else "ready_for_listening_review",
            "recommendations": [item["recommendation"] for item in report["findings"]],
            "measurements_required": ["integrated_loudness_lufs", "true_peak_dbfs", "sample_peak_dbfs"],
            "note": "Configuration-only guidance; run post-render audio QA and listen to the exported mix."}
