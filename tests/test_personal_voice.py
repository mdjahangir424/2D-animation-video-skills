import json
import pytest
import tts

def test_profile_path_can_be_overridden(monkeypatch, tmp_path):
    target = tmp_path / "profile.json"
    monkeypatch.setenv("ANIMATION_VOICE_PROFILE", str(target))
    assert tts.profile_path() == target

def test_load_profile_returns_enrolled_voice(monkeypatch, tmp_path):
    target = tmp_path / "profile.json"
    target.write_text(json.dumps({"provider": "elevenlabs", "voice_id": "voice-123"}), encoding="utf-8")
    monkeypatch.setenv("ANIMATION_VOICE_PROFILE", str(target))
    assert tts.load_profile()["voice_id"] == "voice-123"

def test_load_profile_rejects_invalid_profile(monkeypatch, tmp_path):
    target = tmp_path / "profile.json"
    target.write_text('{"provider":"edge"}', encoding="utf-8")
    monkeypatch.setenv("ANIMATION_VOICE_PROFILE", str(target))
    with pytest.raises(tts.VoiceError):
        tts.load_profile()

def test_personal_voice_requires_api_key(monkeypatch, tmp_path):
    monkeypatch.setenv("ANIMATION_VOICE_PROFILE", str(tmp_path / "profile.json"))
    (tmp_path / "profile.json").write_text(
        json.dumps({"provider": "elevenlabs", "voice_id": "voice-123"}), encoding="utf-8")
    monkeypatch.delenv("ELEVENLABS_API_KEY", raising=False)
    with pytest.raises(tts.VoiceError, match="ELEVENLABS_API_KEY"):
        tts._synthesize_elevenlabs("বাংলা কথা", tmp_path / "voice.mp3", tts.load_profile())
