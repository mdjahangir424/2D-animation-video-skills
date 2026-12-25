import importlib.util
from pathlib import Path

MODULE_PATH = Path(__file__).resolve().parents[1] / "app.py"
spec = importlib.util.spec_from_file_location("animation_app", MODULE_PATH)
app = importlib.util.module_from_spec(spec)
assert spec.loader is not None
spec.loader.exec_module(app)

def test_split_story_keeps_bengali_sentences():
    assert app.split_story("নদীর পাড়ে একটি গ্রাম। সেখানে জেলে থাকে।") == [
        "নদীর পাড়ে একটি গ্রাম।", "সেখানে জেলে থাকে।"]

def test_split_story_caps_scene_count():
    story = " ".join(f"Scene {i}." for i in range(12))
    assert len(app.split_story(story, max_scenes=8)) == 8

def test_build_scene_config_creates_scenes_and_preserves_duration(tmp_path):
    audio = tmp_path / "voice.wav"
    audio.write_bytes(b"placeholder")
    cfg = app.build_scene_config("একটি গল্প শুরু হলো। তারপর নৌকা চলল।",
                                 str(audio), 12.0, aspect="9:16")
    assert (cfg["width"], cfg["height"], cfg["fps"]) == (720,1280,24)
    assert cfg["audio"] == str(audio.resolve())
    assert len(cfg["scenes"]) == 2
    assert abs(sum(s["duration"] for s in cfg["scenes"])-12.0) < 1e-8
    for scene in cfg["scenes"]:
        assert any(o["type"]=="person" and o["lip_sync"] for o in scene["objects"])
        assert scene["captions"]

def test_empty_story_is_rejected(tmp_path):
    try:
        app.build_scene_config(" ",str(tmp_path/"voice.wav"),5)
    except ValueError as exc:
        assert "story" in str(exc).lower()
    else:
        raise AssertionError("Empty story should be rejected")

def test_transcribe_words_uses_selected_model_and_bengali_context(monkeypatch):
    from types import SimpleNamespace

    calls = {}

    class FakeModel:
        def transcribe(self, path, **options):
            calls["path"] = path
            calls["options"] = options
            word = SimpleNamespace(word="আমি", start=0.1, end=0.5)
            return ([SimpleNamespace(words=[word])], SimpleNamespace())

    monkeypatch.setattr(app, "_whisper", lambda model_size: (
        calls.update(model_size=model_size) or FakeModel()
    ))
    words = app.transcribe_words(
        "voice.wav", model_size="medium", language="bn",
        initial_prompt="আমি ভালো আছি",
    )

    assert calls["model_size"] == "medium"
    assert calls["options"]["language"] == "bn"
    assert calls["options"]["initial_prompt"] == "আমি ভালো আছি"
    assert words == [{"word": "আমি", "start": 0.1, "end": 0.5}]

