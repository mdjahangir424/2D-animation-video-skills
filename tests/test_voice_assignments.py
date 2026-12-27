import json

import pytest

import story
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


def configure(monkeypatch, tmp_path):
    monkeypatch.setenv("ANIMATION_VOICE_PROFILE", str(tmp_path / "profile.json"))
    voice_profiles.save_profile(profile("voice-a", "Narrator Voice"))
    voice_profiles.save_profile(profile("voice-b", "Rahim Voice"), activate=False)
    voice_profiles.save_profile(profile("voice-c", "Mother Voice"), activate=False)


def test_assign_speaker_and_narrator_to_different_profiles(monkeypatch, tmp_path):
    configure(monkeypatch, tmp_path)
    voice_profiles.assign_speaker("রাহিম", "voice-b")
    voice_profiles.assign_speaker("মা", "voice-c")
    voice_profiles.assign_speaker("narrator", "voice-a")

    assert voice_profiles.profile_for_speaker("রাহিম")["voice_id"] == "voice-b"
    assert voice_profiles.profile_for_speaker("মা")["voice_id"] == "voice-c"
    assert voice_profiles.profile_for_speaker(None)["voice_id"] == "voice-a"


def test_unassigned_speaker_falls_back_to_active_profile(monkeypatch, tmp_path):
    configure(monkeypatch, tmp_path)
    voice_profiles.activate_profile("voice-c")

    assert voice_profiles.profile_for_speaker("দাদু")["voice_id"] == "voice-c"
    assert voice_profiles.profile_for_speaker(None)["voice_id"] == "voice-c"


def test_assignment_rejects_unknown_profile(monkeypatch, tmp_path):
    configure(monkeypatch, tmp_path)
    with pytest.raises(ValueError, match="not registered"):
        voice_profiles.assign_speaker("রাহিম", "missing")


def test_clearing_assignment_restores_active_voice(monkeypatch, tmp_path):
    configure(monkeypatch, tmp_path)
    voice_profiles.assign_speaker("রাহিম", "voice-b")
    voice_profiles.assign_speaker("রাহিম", None)

    assert "রাহিম" not in voice_profiles.list_assignments()
    assert voice_profiles.profile_for_speaker("রাহিম")["voice_id"] == "voice-a"


def test_removing_profile_cleans_its_character_assignments(monkeypatch, tmp_path):
    configure(monkeypatch, tmp_path)
    voice_profiles.assign_speaker("রাহিম", "voice-b")

    voice_profiles.remove_profile("voice-b")

    assert voice_profiles.list_assignments() == {}
    assert voice_profiles.profile_for_speaker("রাহিম")["voice_id"] == "voice-a"


def test_assignment_file_is_private_and_outside_repository(monkeypatch, tmp_path):
    configure(monkeypatch, tmp_path)
    voice_profiles.assign_speaker("রাহিম", "voice-b")

    path = voice_profiles.assignment_path()
    assert path == tmp_path / "speaker_assignments.json"
    assert json.loads(path.read_text(encoding="utf-8")) == {"রাহিম": "voice-b"}


def test_story_routes_each_line_using_character_identity(monkeypatch, tmp_path):
    script = "রাহিম = boy\nমা = woman\nবর্ণনা: গ্রামের সকাল।\nরাহিম: মা, আসছি।\nমা: সাবধানে যাস।"
    routed = []

    def route(line, preset, path, speaker):
        routed.append((line, preset, speaker))
        path.write_bytes(b"mock-audio")
        return path

    monkeypatch.setattr(story, "_length", lambda path: 1.0)

    def fake_ffmpeg(command, **kwargs):
        output = command[-1]
        with open(output, "wb") as audio:
            audio.write(b"mixed-audio")
        return type("Result", (), {"returncode": 0})()

    monkeypatch.setattr(story.subprocess, "run", fake_ffmpeg)
    monkeypatch.setattr(story.render, "validate", lambda config: None)
    cfg = story.build(script, base=tmp_path, workdir=tmp_path, voice_for_speaker=route)

    assert [speaker for _, _, speaker in routed] == [None, "রাহিম", "মা"]
    assert [preset for _, preset, _ in routed] == [None, "boy", "woman"]
    assert cfg["audio"] == str((tmp_path / "voices.wav").resolve())


def test_synthesize_with_explicit_profile_does_not_change_active_profile(monkeypatch, tmp_path):
    active = tmp_path / "profile.json"
    active.write_text(json.dumps(profile("active-id", "Active")), encoding="utf-8")
    monkeypatch.setenv("ANIMATION_VOICE_PROFILE", str(active))
    monkeypatch.setenv("ELEVENLABS_API_KEY", "test-key")
    seen = []

    class Response:
        content = b"voice-audio"

        @staticmethod
        def raise_for_status():
            return None

    def post(url, **kwargs):
        seen.append(url)
        return Response()

    import sys
    import types
    monkeypatch.setitem(sys.modules, "requests", types.SimpleNamespace(post=post))
    output = tmp_path / "selected.mp3"
    tts.synthesize_with_profile("সংলাপ", "boy", output, profile("character-id", "Character"))
    assert seen == ["https://api.elevenlabs.io/v1/text-to-speech/character-id"]
    assert tts.load_profile()["voice_id"] == "active-id"
