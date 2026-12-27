import json

import voice_ui


def test_profile_status_reports_unconfigured_voice(monkeypatch, tmp_path):
    monkeypatch.setenv("ANIMATION_VOICE_PROFILE", str(tmp_path / "missing.json"))
    status = voice_ui.get_profile_status()
    assert status == {"configured": False, "error": None}


def test_profile_status_masks_voice_id(monkeypatch, tmp_path):
    profile = tmp_path / "profile.json"
    profile.write_text(json.dumps({
        "provider": "elevenlabs",
        "voice_id": "sensitive-voice-1234",
        "voice_name": "আমার ভয়েস",
    }), encoding="utf-8")
    monkeypatch.setenv("ANIMATION_VOICE_PROFILE", str(profile))
    status = voice_ui.get_profile_status()
    assert status["configured"] is True
    assert status["name"] == "আমার ভয়েস"
    assert status["voice_id_hint"] == "••••1234"
    assert "sensitive-voice-1234" not in str(status)


def test_profile_status_surfaces_corrupt_profile(monkeypatch, tmp_path):
    profile = tmp_path / "profile.json"
    profile.write_text("{broken", encoding="utf-8")
    monkeypatch.setenv("ANIMATION_VOICE_PROFILE", str(profile))
    status = voice_ui.get_profile_status()
    assert status["configured"] is False
    assert "Could not read voice profile" in status["error"]
