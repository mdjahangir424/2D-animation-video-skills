"""Configurable audio bus mixing, ducking and final mastering controls."""
from __future__ import annotations

import math

PRESETS = {
    "web_video": {"target_lufs": -14.0, "true_peak_dbfs": -2.0, "lra": 11.0},
    "podcast": {"target_lufs": -16.0, "true_peak_dbfs": -1.5, "lra": 9.0},
    "cinematic": {"target_lufs": -18.0, "true_peak_dbfs": -2.0, "lra": 14.0},
    "broadcast": {"target_lufs": -23.0, "true_peak_dbfs": -1.0, "lra": 7.0},
}


def _number(value, name):
    try:
        result = float(value)
    except (TypeError, ValueError):
        raise ValueError(f"{name} must be a finite number.") from None
    if not math.isfinite(result):
        raise ValueError(f"{name} must be a finite number.")
    return result


def normalize_settings(settings=None):
    """Validate project mastering settings; defaults preserve the previous web-video mix."""
    source = dict(settings or {})
    preset = source.get("preset", "web_video")
    if preset not in PRESETS:
        raise ValueError(f"Unknown mastering preset: {preset}")
    defaults = PRESETS[preset]
    master_volume = _number(source.get("master_volume", 1.0), "master_volume")
    sfx_bus_volume = _number(source.get("sfx_bus_volume", 1.0), "sfx_bus_volume")
    target_lufs = _number(source.get("target_lufs", defaults["target_lufs"]), "target_lufs")
    true_peak = _number(source.get("true_peak_dbfs", defaults["true_peak_dbfs"]), "true_peak_dbfs")
    lra = _number(source.get("lra", defaults["lra"]), "lra")
    threshold = _number(source.get("ducking_threshold", 0.03), "ducking_threshold")
    ratio = _number(source.get("ducking_ratio", 6.0), "ducking_ratio")
    attack = _number(source.get("ducking_attack_ms", 20.0), "ducking_attack_ms")
    release = _number(source.get("ducking_release_ms", 350.0), "ducking_release_ms")
    if not 0 <= master_volume <= 2:
        raise ValueError("master_volume must be between 0 and 2.")
    if not 0 <= sfx_bus_volume <= 2:
        raise ValueError("sfx_bus_volume must be between 0 and 2.")
    if not -24 <= target_lufs <= -9:
        raise ValueError("target_lufs must be between -24 and -9 LUFS.")
    if not -9 <= true_peak <= -0.1:
        raise ValueError("true_peak_dbfs must be between -9 and -0.1 dBFS.")
    if not 1 <= lra <= 20:
        raise ValueError("lra must be between 1 and 20 LU.")
    if not 0.0001 <= threshold <= 0.5:
        raise ValueError("ducking_threshold must be between 0.0001 and 0.5.")
    if not 1 <= ratio <= 20:
        raise ValueError("ducking_ratio must be between 1 and 20.")
    if not 1 <= attack <= 1000 or not 10 <= release <= 5000:
        raise ValueError("Ducking attack must be 1–1000 ms and release 10–5000 ms.")
    return {
        "preset": preset, "master_volume": round(master_volume, 4),
        "sfx_bus_volume": round(sfx_bus_volume, 4),
        "target_lufs": round(target_lufs, 2), "true_peak_dbfs": round(true_peak, 2),
        "lra": round(lra, 2), "ducking_enabled": bool(source.get("ducking_enabled", True)),
        "ducking_threshold": round(threshold, 5), "ducking_ratio": round(ratio, 3),
        "ducking_attack_ms": round(attack, 2), "ducking_release_ms": round(release, 2),
    }


def mastering_filter(config):
    """Build final master gain, EBU R128 loudness normalization and true-peak limiting."""
    settings = normalize_settings((config or {}).get("audio_mastering"))
    limiter = 10 ** (settings["true_peak_dbfs"] / 20.0)
    return (
        f"volume={settings['master_volume']:.4f},"
        f"loudnorm=I={settings['target_lufs']:.2f}:"
        f"TP={settings['true_peak_dbfs']:.2f}:LRA={settings['lra']:.2f}:linear=false,"
        f"alimiter=limit={limiter:.6f}:level=disabled,aresample=48000"
    )


def ducking_filter(config):
    """Return a validated sidechain compressor filter for music/SFX buses."""
    settings = normalize_settings((config or {}).get("audio_mastering"))
    if not settings["ducking_enabled"]:
        return "sidechaincompress=threshold=0.5:ratio=1:attack=20:release=350"
    return (
        f"sidechaincompress=threshold={settings['ducking_threshold']:.5f}:"
        f"ratio={settings['ducking_ratio']:.3f}:"
        f"attack={settings['ducking_attack_ms']:.2f}:"
        f"release={settings['ducking_release_ms']:.2f}"
    )


def pre_export_report(config):
    """Return a non-destructive readiness report for project audio settings."""
    source = config or {}
    report = {"ready": True, "preset": None, "tracks": [], "warnings": [], "errors": []}
    try:
        settings = normalize_settings(source.get("audio_mastering"))
    except ValueError as exc:
        report["ready"] = False
        report["errors"].append(str(exc))
        return report
    report["preset"] = settings["preset"]
    report["mastering"] = settings
    for key, label in (("audio", "Voice"), ("music", "Music")):
        if source.get(key):
            report["tracks"].append(label)
    if any(scene.get("sounds") for scene in source.get("scenes", []) if isinstance(scene, dict)):
        report["tracks"].append("SFX")
    if not report["tracks"]:
        report["warnings"].append("No audio, music or SFX track is configured.")
    if settings["master_volume"] == 0:
        report["warnings"].append("Master volume is zero; the exported audio will be silent.")
    if not settings["ducking_enabled"] and source.get("audio") and source.get("music"):
        report["warnings"].append("Voice ducking is disabled while both voice and music are present.")
    report["tracks"] = list(dict.fromkeys(report["tracks"]))
    return report


def sfx_bus_filter(config):
    """Return the global SFX bus gain filter."""
    settings = normalize_settings((config or {}).get("audio_mastering"))
    return f"volume={settings['sfx_bus_volume']:.4f}"
