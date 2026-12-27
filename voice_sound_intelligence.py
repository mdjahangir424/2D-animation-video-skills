"""Voice and sound intelligence diagnostics for compiled animation projects.

The helpers are deterministic and advisory. They do not clone voices, infer
emotion from waveforms, or claim acoustic/perceptual validation.
"""
from __future__ import annotations

import math

try:
    import voice_profiles
except ImportError:  # pragma: no cover - package-less CLI environments
    voice_profiles = None


def _finite(value, name):
    try:
        number = float(value)
    except (TypeError, ValueError):
        raise ValueError(f"{name} must be a finite number.") from None
    if not math.isfinite(number):
        raise ValueError(f"{name} must be a finite number.")
    return number


def _span(item):
    try:
        start, end = _finite(item["start"], "start"), _finite(item["end"], "end")
    except (KeyError, TypeError, ValueError):
        return None
    if start < 0 or end <= start:
        return None
    return start, end


def analyze_voice_continuity(config, assignments=None):
    """Check stable speaker-to-voice routing and dialogue timing across scenes."""
    source = config or {}
    assignments = dict(assignments or {})
    scenes = source.get("scenes") or []
    errors, warnings, speakers = [], [], {}
    voice_for = {}
    for scene_index, scene in enumerate(scenes):
        if not isinstance(scene, dict):
            errors.append(f"Scene {scene_index + 1} is not an object.")
            continue
        for caption in scene.get("captions", []):
            speaker = caption.get("speaker_id")
            if speaker is None:
                speaker = caption.get("speaker")
            if not speaker or str(speaker).casefold() in ("narrator", "বর্ণনা"):
                speaker = "narrator"
            speaker = str(speaker)
            span = _span(caption)
            if span is None:
                errors.append(f"Scene {scene_index + 1}: invalid dialogue timing for {speaker!r}.")
                continue
            speakers.setdefault(speaker, []).append({
                "scene": scene_index, "start": span[0], "end": span[1],
            })
            selected = caption.get("voice_profile_id") or caption.get("voice_id") or assignments.get(speaker)
            if selected:
                voice_for.setdefault(speaker, set()).add(str(selected))
    for speaker, voices in sorted(voice_for.items()):
        if len(voices) > 1:
            errors.append(f"{speaker!r} is assigned multiple voice profiles: {', '.join(sorted(voices))}.")
    for speaker, turns in sorted(speakers.items()):
        turns.sort(key=lambda item: (item["scene"], item["start"]))
        if speaker not in assignments:
            warnings.append(f"{speaker!r} has no explicit voice assignment; synthesis fallback may vary by active profile.")
        for left, right in zip(turns, turns[1:]):
            if left["scene"] == right["scene"] and right["start"] < left["end"]:
                warnings.append(f"{speaker!r} has overlapping dialogue captions in scene {left['scene'] + 1}.")
    return {
        "result": "FAIL" if errors else ("PASS_WITH_LIMITATION" if warnings else "PASS"),
        "speaker_count": len(speakers),
        "speakers": [
            {"speaker_id": speaker, "turn_count": len(turns),
             "voice_profile": next(iter(voice_for[speaker])) if len(voice_for.get(speaker, set())) == 1 else None}
            for speaker, turns in sorted(speakers.items())
        ],
        "errors": errors, "warnings": warnings,
        "claim": "speaker_assignment_and_caption_timing_checked; voice_identity_similarity_not_measured",
    }


def recommend_mix(config):
    """Return conservative dialogue/music gain guidance from configured levels."""
    source = config or {}
    voice = _finite(source.get("voice_volume", 1.0), "voice_volume")
    music = _finite(source.get("music_volume", 0.18), "music_volume")
    if not 0 <= voice <= 2 or not 0 <= music <= 2:
        raise ValueError("voice_volume and music_volume must be between 0 and 2.")
    ratio = music / max(voice, 0.001)
    if voice == 0 and music > 0:
        level, suggestion = "review", "Voice is muted while music is active; confirm this is intentional."
    elif ratio > 0.45:
        level, suggestion = "review", "Audition dialogue intelligibility; consider reducing music or enabling voice ducking."
    elif ratio > 0.25:
        level, suggestion = "tip", "Check music masking on small speakers and during quiet dialogue."
    else:
        level, suggestion = "info", "Configured music-to-voice gain ratio is conservative; verify by listening."
    return {
        "level": level, "voice_gain": round(voice, 4), "music_gain": round(music, 4),
        "music_to_voice_ratio": round(ratio, 4), "recommendation": suggestion,
        "claim": "configuration_ratio_only; no perceptual masking measurement",
    }


def plan_scene_ambience(config):
    """Use the project's existing deterministic environment sound rules per scene."""
    try:
        import story
    except ImportError:
        from . import story
    results = []
    for index, scene in enumerate((config or {}).get("scenes") or []):
        duration = _finite(scene.get("duration", 0), "scene duration")
        if duration <= 0:
            raise ValueError(f"Scene {index + 1} duration must be positive.")
        env = scene.get("environment", scene.get("env", "park"))
        time = scene.get("time", "day")
        weather = scene.get("weather")
        existing = scene.get("sounds") or []
        written = {str(item.get("name")) for item in existing if not item.get("auto")}
        suggestions = story.scene_sounds(env, time, weather, duration, written)
        results.append({
            "scene_index": index, "environment": env, "time": time,
            "weather": weather, "suggested_sounds": suggestions,
            "claim": "rule_based_environment_sound_suggestions; audition_required",
        })
    return results


def analyze_project(config, assignments=None):
    """Combine voice continuity, mix guidance, and scene ambience suggestions."""
    return {
        "voice_continuity": analyze_voice_continuity(config, assignments),
        "mix": recommend_mix(config),
        "scene_ambience": plan_scene_ambience(config),
        "engine": "deterministic_rules",
        "is_trained_ai": False,
    }
