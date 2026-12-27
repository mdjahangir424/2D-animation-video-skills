import pytest

import audio_intelligence as ai


def test_defaults_are_neutral_for_existing_projects():
    assert ai.normalize_settings()["enabled"] is False
    assert ai.dialogue_filter({}) == ""
    assert ai.scene_music_filter({}) == "volume=1"


@pytest.mark.parametrize("settings", [
    {"noise_reduction_strength": 31},
    {"music_transition_seconds": 6},
    {"dialogue_presence_db": 7},
    {"dialogue_highpass_hz": 20},
])
def test_invalid_settings_rejected(settings):
    with pytest.raises(ValueError):
        ai.normalize_settings(settings)


def test_dialogue_filter_is_opt_in_and_composes_clarity_and_denoise():
    config = {"audio_intelligence": {"enabled": True, "dialogue_clarity": True,
                                     "noise_reduction": True}}
    result = ai.dialogue_filter(config)
    assert "highpass=f=80.0" in result
    assert "acompressor=" in result
    assert "afftdn=" in result


def test_scene_music_filter_uses_scene_intensity_and_transition():
    config = {"audio_intelligence": {"enabled": True, "scene_aware_music": True,
                                     "music_transition_seconds": 1},
              "scenes": [{"duration": 5, "music_intensity": 0.4},
                         {"duration": 5, "music_intensity": 1.2}]}
    result = ai.scene_music_filter(config)
    assert "volume='" in result and "0.4000" in result and "1.2000" in result


def test_scene_music_rejects_invalid_intensity():
    with pytest.raises(ValueError):
        ai.scene_music_filter({"audio_intelligence": {"enabled": True, "scene_aware_music": True},
                               "scenes": [{"duration": 3, "music_intensity": 3}]})


def test_analysis_is_explainable_and_does_not_claim_ai_model():
    report = ai.analyze_audio_balance({"audio": "voice.wav", "music": "music.mp3",
                                      "music_volume": 0.8})
    assert report["is_trained_ai"] is False
    assert any(item["code"] == "music_may_mask_voice" for item in report["findings"])
    assert ai.mastering_recommendation({"audio": "voice.wav"})["status"] in {
        "review", "ready_for_listening_review"}
