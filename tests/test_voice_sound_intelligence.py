import pytest

from voice_sound_intelligence import (
    analyze_project, analyze_voice_continuity, plan_scene_ambience, recommend_mix,
)


def project():
    return {
        "voice_volume": 1.0,
        "music_volume": 0.18,
        "scenes": [
            {
                "duration": 4,
                "environment": "village",
                "time": "day",
                "weather": None,
                "captions": [
                    {"start": 0.2, "end": 1.1, "speaker_id": "রাহিম"},
                    {"start": 1.5, "end": 2.2, "speaker_id": "মা"},
                ],
                "sounds": [],
            },
            {
                "duration": 3,
                "environment": "river",
                "time": "night",
                "weather": None,
                "captions": [{"start": 0.3, "end": 1.0, "speaker_id": "রাহিম"}],
                "sounds": [],
            },
        ],
    }


def test_voice_assignment_consistency_passes_for_stable_profiles():
    report = analyze_voice_continuity(project(), {"রাহিম": "voice-a", "মা": "voice-b"})
    assert report["result"] == "PASS"
    assert report["speaker_count"] == 2


def test_voice_assignment_missing_profile_is_advisory():
    report = analyze_voice_continuity(project(), {"রাহিম": "voice-a"})
    assert report["result"] == "PASS_WITH_LIMITATION"
    assert any("no explicit voice assignment" in warning for warning in report["warnings"])


def test_multiple_profiles_for_same_speaker_fail():
    data = project()
    data["scenes"][0]["captions"][0]["voice_profile_id"] = "voice-a"
    data["scenes"][1]["captions"][0]["voice_profile_id"] = "voice-c"
    report = analyze_voice_continuity(data)
    assert report["result"] == "FAIL"
    assert any("multiple voice profiles" in error for error in report["errors"])


def test_invalid_caption_timing_fails():
    data = project()
    data["scenes"][0]["captions"][0]["end"] = 0
    assert analyze_voice_continuity(data)["result"] == "FAIL"


def test_mix_recommendation_flags_high_music_ratio():
    report = recommend_mix({"voice_volume": 1, "music_volume": 0.7})
    assert report["level"] == "review"
    assert "intelligibility" in report["recommendation"]


def test_mix_recommendation_validates_ranges():
    with pytest.raises(ValueError):
        recommend_mix({"voice_volume": 3, "music_volume": 0.1})


def test_scene_ambience_uses_existing_environment_rules():
    results = plan_scene_ambience(project())
    assert len(results) == 2
    village = results[0]["suggested_sounds"]
    river = results[1]["suggested_sounds"]
    assert any(sound["name"] == "birds" for sound in village)
    assert any(sound["name"] == "water" for sound in river)
    assert any(sound["name"] == "crickets" for sound in river)


def test_combined_report_is_explicitly_rule_based():
    report = analyze_project(project(), {"রাহিম": "voice-a", "মা": "voice-b"})
    assert report["engine"] == "deterministic_rules"
    assert report["is_trained_ai"] is False
    assert report["voice_continuity"]["result"] == "PASS"
