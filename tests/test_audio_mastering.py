import pytest

import audio_mastering


def test_defaults_preserve_web_video_mastering_target():
    result = audio_mastering.normalize_settings()
    assert result["preset"] == "web_video"
    assert result["target_lufs"] == -14
    assert result["true_peak_dbfs"] == -2
    assert result["master_volume"] == 1


@pytest.mark.parametrize("settings", [
    {"master_volume": -0.1}, {"master_volume": 2.1}, {"sfx_bus_volume": 2.1},
    {"target_lufs": -30}, {"target_lufs": -8},
    {"true_peak_dbfs": 0}, {"true_peak_dbfs": -10},
    {"lra": 0}, {"ducking_ratio": 21},
    {"ducking_threshold": 0}, {"ducking_attack_ms": 0},
    {"ducking_release_ms": 6000}, {"preset": "unknown"},
])
def test_invalid_mastering_settings_are_rejected(settings):
    with pytest.raises(ValueError):
        audio_mastering.normalize_settings(settings)


def test_mastering_filter_has_loudness_and_peak_stages():
    result = audio_mastering.mastering_filter({
        "audio_mastering": {"master_volume": 0.8, "target_lufs": -16,
                            "true_peak_dbfs": -1.5, "lra": 9}
    })
    assert result.startswith("volume=0.8000,loudnorm=I=-16.00")
    assert "alimiter=limit=" in result
    assert "aresample=48000" in result


def test_ducking_filter_is_configurable_and_can_be_disabled():
    enabled = audio_mastering.ducking_filter({
        "audio_mastering": {"ducking_ratio": 8, "ducking_attack_ms": 35}
    })
    assert "ratio=8.000" in enabled and "attack=35.00" in enabled
    disabled = audio_mastering.ducking_filter({
        "audio_mastering": {"ducking_enabled": False}
    })
    assert "ratio=1" in disabled


def test_pre_export_report_lists_tracks_and_warnings():
    report = audio_mastering.pre_export_report({
        "audio": "voice.wav", "music": "music.mp3",
        "scenes": [{"sounds": [{"name": "bell"}]}],
    })
    assert report["ready"]
    assert report["tracks"] == ["Voice", "Music", "SFX"]
    assert report["preset"] == "web_video"


def test_pre_export_report_flags_invalid_settings_and_silent_master():
    invalid = audio_mastering.pre_export_report({"audio_mastering": {"master_volume": 3}})
    assert not invalid["ready"] and invalid["errors"]
    silent = audio_mastering.pre_export_report({"audio": "voice.wav",
                                                "audio_mastering": {"master_volume": 0}})
    assert any("zero" in warning for warning in silent["warnings"])


def test_sfx_bus_filter_applies_global_gain():
    assert audio_mastering.sfx_bus_filter({"audio_mastering": {"sfx_bus_volume": 0.4}}) == "volume=0.4000"
