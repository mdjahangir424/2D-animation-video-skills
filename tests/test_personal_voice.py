import json
import sys
import types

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


def test_synthesize_uses_personal_voice_and_writes_mp3(monkeypatch, tmp_path):
    profile_file = tmp_path / "profile.json"
    profile_file.write_text(json.dumps({
        "provider": "elevenlabs",
        "voice_id": "voice-123",
        "model_id": "eleven_v3",
        "stability": 0.4,
        "similarity_boost": 0.9,
    }), encoding="utf-8")
    monkeypatch.setenv("ANIMATION_VOICE_PROFILE", str(profile_file))
    monkeypatch.setenv("ELEVENLABS_API_KEY", "test-api-key")

    calls = []
    response = types.SimpleNamespace(content=b"fake-mp3-audio", raise_for_status=lambda: None)

    def fake_post(url, **kwargs):
        calls.append((url, kwargs))
        return response

    monkeypatch.setitem(sys.modules, "requests", types.SimpleNamespace(post=fake_post))
    output = tmp_path / "nested" / "voice.mp3"

    result = tts.synthesize("আমার বাংলা গল্প", "boy", output)

    assert result == output
    assert output.read_bytes() == b"fake-mp3-audio"
    assert len(calls) == 1
    url, kwargs = calls[0]
    assert url == "https://api.elevenlabs.io/v1/text-to-speech/voice-123"
    assert kwargs["headers"]["xi-api-key"] == "test-api-key"
    assert kwargs["params"] == {"output_format": "mp3_44100_128"}
    assert kwargs["json"] == {
        "text": "আমার বাংলা গল্প",
        "model_id": "eleven_v3",
        "voice_settings": {
            "stability": 0.4,
            "similarity_boost": 0.9,
            "use_speaker_boost": True,
        },
    }
    assert kwargs["timeout"] == 120


def test_synthesis_reports_provider_error(monkeypatch, tmp_path):
    profile = {"provider": "elevenlabs", "voice_id": "voice-123"}
    monkeypatch.setenv("ELEVENLABS_API_KEY", "test-api-key")

    class ProviderError(Exception):
        def __init__(self):
            self.response = types.SimpleNamespace(text="voice quota exceeded")

    class FailedResponse:
        content = b""

        def raise_for_status(self):
            raise ProviderError()

    monkeypatch.setitem(
        sys.modules,
        "requests",
        types.SimpleNamespace(post=lambda *args, **kwargs: FailedResponse()),
    )

    with pytest.raises(tts.VoiceError, match="voice quota exceeded"):
        tts._synthesize_elevenlabs("বাংলা কথা", tmp_path / "voice.mp3", profile)
    assert not (tmp_path / "voice.mp3").exists()
