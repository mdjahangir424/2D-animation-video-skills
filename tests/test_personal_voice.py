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


def test_personal_voice_rejects_empty_audio_response(monkeypatch, tmp_path):
    monkeypatch.setenv("ELEVENLABS_API_KEY", "test-api-key")
    response = types.SimpleNamespace(content=b"", raise_for_status=lambda: None)
    monkeypatch.setitem(sys.modules, "requests", types.SimpleNamespace(
        post=lambda *args, **kwargs: response))
    output = tmp_path / "empty.mp3"

    with pytest.raises(tts.VoiceError, match="empty audio"):
        tts._synthesize_elevenlabs("বাংলা কথা", output, {
            "provider": "elevenlabs", "voice_id": "voice-123"})
    assert not output.exists()


def test_story_build_uses_personal_voice_for_narration_and_dialogue(
        monkeypatch, tmp_path):
    import story

    profile_file = tmp_path / "profile.json"
    profile_file.write_text(json.dumps({
        "provider": "elevenlabs", "voice_id": "voice-story-test",
    }), encoding="utf-8")
    monkeypatch.setenv("ANIMATION_VOICE_PROFILE", str(profile_file))
    monkeypatch.setenv("ELEVENLABS_API_KEY", "test-api-key")

    generated_texts = []

    def fake_post(url, **kwargs):
        assert url.endswith("/voice-story-test")
        generated_texts.append(kwargs["json"]["text"])
        return types.SimpleNamespace(content=b"mock-mp3", raise_for_status=lambda: None)

    monkeypatch.setitem(sys.modules, "requests", types.SimpleNamespace(post=fake_post))
    monkeypatch.setattr(story, "_length", lambda path: 1.0)

    def fake_ffmpeg(command, **kwargs):
        output = command[-1]
        with open(output, "wb") as audio:
            audio.write(b"mock-mixed-wav")
        return types.SimpleNamespace(returncode=0)

    monkeypatch.setattr(story.subprocess, "run", fake_ffmpeg)
    monkeypatch.setattr(story.render, "validate", lambda config: None)

    script = "রাহিম = boy\nসকালে রাহিম মাঠে গেল।\nরাহিম: মা, আমি আসছি!"
    config = story.build(script, base=tmp_path, workdir=tmp_path, speak=tts.synthesize)

    assert generated_texts == ["সকালে রাহিম মাঠে গেল।", "মা, আমি আসছি!"]
    assert config["audio"] == str((tmp_path / "voices.wav").resolve())
    assert (tmp_path / "voices.wav").read_bytes() == b"mock-mixed-wav"
    rahim = next(obj for obj in config["scenes"][0]["objects"] if obj.get("name") == "রাহিম")
    assert rahim["lip_sync"] is True
    assert len(rahim["speaking"]) == 1


def test_synthesize_accepts_scoped_api_key_without_environment(monkeypatch, tmp_path):
    profile_file = tmp_path / "profile.json"
    profile_file.write_text(json.dumps({
        "provider": "elevenlabs", "voice_id": "voice-scoped",
    }), encoding="utf-8")
    monkeypatch.setenv("ANIMATION_VOICE_PROFILE", str(profile_file))
    monkeypatch.delenv("ELEVENLABS_API_KEY", raising=False)
    captured = {}
    response = types.SimpleNamespace(content=b"scoped-mp3", raise_for_status=lambda: None)

    def fake_post(url, **kwargs):
        captured.update(kwargs)
        return response

    monkeypatch.setitem(sys.modules, "requests", types.SimpleNamespace(post=fake_post))
    output = tmp_path / "scoped.mp3"
    tts.synthesize("পরীক্ষা", None, output, api_key="session-only-key")
    assert captured["headers"]["xi-api-key"] == "session-only-key"
    assert output.read_bytes() == b"scoped-mp3"


def test_enroll_accepts_scoped_api_key_without_environment(monkeypatch, tmp_path):
    import voice_profile

    sample = tmp_path / "sample.mp3"
    sample.write_bytes(b"voice-sample")
    destination = tmp_path / "profile.json"
    monkeypatch.setenv("ANIMATION_VOICE_PROFILE", str(destination))
    monkeypatch.delenv("ELEVENLABS_API_KEY", raising=False)
    captured = {}
    response = types.SimpleNamespace(
        raise_for_status=lambda: None, json=lambda: {"voice_id": "enrolled-123"})

    def fake_post(url, **kwargs):
        captured.update(kwargs)
        return response

    monkeypatch.setitem(sys.modules, "requests", types.SimpleNamespace(post=fake_post))
    profile = voice_profile.enroll(
        sample, "My Voice", confirmed=True, api_key="session-only-key")
    assert captured["headers"]["xi-api-key"] == "session-only-key"
    assert profile["voice_id"] == "enrolled-123"
    assert json.loads(destination.read_text(encoding="utf-8"))["voice_id"] == "enrolled-123"


def test_personal_voice_adds_eleven_v3_emotion_tag(monkeypatch, tmp_path):
    monkeypatch.setenv("ELEVENLABS_API_KEY", "test-api-key")
    captured = {}
    response = types.SimpleNamespace(content=b"tagged-mp3", raise_for_status=lambda: None)

    def fake_post(url, **kwargs):
        captured.update(kwargs)
        return response

    monkeypatch.setitem(sys.modules, "requests", types.SimpleNamespace(post=fake_post))
    output = tmp_path / "emotion.mp3"
    tts._synthesize_elevenlabs(
        "আজ খুব ভালো লাগছে!", output,
        {"provider": "elevenlabs", "voice_id": "voice-123", "model_id": "eleven_v3"},
        emotion="happy",
    )
    assert captured["json"]["text"] == "[excited] আজ খুব ভালো লাগছে!"
    assert output.read_bytes() == b"tagged-mp3"
