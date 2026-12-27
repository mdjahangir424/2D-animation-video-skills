import json

import pytest

import tts
import voice_profiles


def profile(voice_id, name):
    return {
        "provider": "elevenlabs",
        "voice_id": voice_id,
        "voice_name": name,
        "model_id": "eleven_v3",
        "stability": 0.5,
        "similarity_boost": 0.85,
    }


def test_save_and_activate_multiple_profiles(monkeypatch, tmp_path):
    monkeypatch.setenv("ANIMATION_VOICE_PROFILE", str(tmp_path / "profile.json"))
    voice_profiles.save_profile(profile("voice-a", "Voice A"))
    voice_profiles.save_profile(profile("voice-b", "Voice B"), activate=False)

    assert [item["name"] for item in voice_profiles.list_profiles()] == ["Voice A", "Voice B"]
    assert tts.load_profile()["voice_id"] == "voice-a"

    voice_profiles.activate_profile("voice-b")
    assert tts.load_profile()["voice_id"] == "voice-b"
    assert [p["active"] for p in voice_profiles.list_profiles()] == [False, True]


def test_registry_migrates_legacy_single_profile(monkeypatch, tmp_path):
    active = tmp_path / "profile.json"
    active.write_text(json.dumps(profile("legacy-id", "Legacy")), encoding="utf-8")
    monkeypatch.setenv("ANIMATION_VOICE_PROFILE", str(active))

    entries = voice_profiles.list_profiles()

    assert entries == [{
        "voice_id": "legacy-id",
        "name": "Legacy",
        "active": True,
        "voice_id_hint": "••••y-id",
    }]


def test_remove_active_selects_remaining_profile(monkeypatch, tmp_path):
    monkeypatch.setenv("ANIMATION_VOICE_PROFILE", str(tmp_path / "profile.json"))
    voice_profiles.save_profile(profile("voice-a", "Voice A"))
    voice_profiles.save_profile(profile("voice-b", "Voice B"))

    remaining = voice_profiles.remove_profile("voice-b")

    assert len(remaining) == 1
    assert remaining[0]["voice_id"] == "voice-a"
    assert remaining[0]["active"] is True
    assert tts.load_profile()["voice_id"] == "voice-a"


def test_remove_last_profile_clears_local_registry_and_active(monkeypatch, tmp_path):
    active = tmp_path / "profile.json"
    monkeypatch.setenv("ANIMATION_VOICE_PROFILE", str(active))
    voice_profiles.save_profile(profile("voice-a", "Voice A"))

    assert voice_profiles.remove_profile("voice-a") == []
    assert not active.exists()
    assert not (tmp_path / "profiles.json").exists()


def test_activate_unknown_profile_fails(monkeypatch, tmp_path):
    monkeypatch.setenv("ANIMATION_VOICE_PROFILE", str(tmp_path / "profile.json"))
    with pytest.raises(ValueError, match="not found"):
        voice_profiles.activate_profile("missing")
