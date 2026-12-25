import math

import pytest

from app import align_words, build_scene_config

STORY = "আমাদের গ্রামে নদী আছে। রাহিম সেখানে যায়।"
TIMES = [(0.5, 1.0), (1.0, 1.4), (1.4, 1.8), (1.8, 2.2), (4.0, 4.5), (4.5, 5.0), (5.0, 5.4)]
HEARD = [{"word": w, "start": a, "end": b} for w, (a, b) in zip(STORY.split(), TIMES)]


def test_exact_words_keep_their_times():
    spans = align_words(STORY.split(), HEARD)
    assert [(round(a, 2), round(b, 2)) for a, b in spans] == TIMES


def test_misspelled_transcript_still_aligns():
    heard = [dict(w) for w in HEARD]
    heard[4]["word"] = "রাহীম"
    assert abs(align_words(STORY.split(), heard)[4][0] - 4.0) < 0.2


def test_unrelated_voice_is_rejected():
    assert align_words(STORY.split(), [{"word": "hello", "start": 0, "end": 1}]) is None


def test_scene_cut_follows_voice_without_drift():
    cfg = build_scene_config(STORY, "voice.wav", 6.0, words=HEARD)
    frames = [math.ceil(s["duration"] * cfg["fps"]) for s in cfg["scenes"]]
    assert frames == [96, 48]
    assert cfg["scenes"][1]["captions"][0]["start"] == 0.0


def test_works_without_transcript():
    cfg = build_scene_config(STORY, "voice.wav", 6.0)
    assert sum(math.ceil(s["duration"] * cfg["fps"]) for s in cfg["scenes"]) == 144


def test_chance_letter_overlap_is_not_a_match():
    script = "এক বনে একটা চালাক শিয়াল বাস করত। সে সবাইকে ঠকাত।".split()
    other = "বাংলাদেশের অর্থনীতি নিয়ে আজ আমরা বিস্তারিত আলোচনা করব সবাইকে স্বাগতম".split()
    heard = [{"word": w, "start": i * 0.4, "end": i * 0.4 + 0.35} for i, w in enumerate(other)]
    assert align_words(script, heard) is None


def test_bengali_ja_and_cha_open_the_mouth():
    from lip_sync import phoneme_to_viseme
    assert {phoneme_to_viseme(p) for p in ("ɟ", "ɟʱ", "c", "cʰ")} == {"CH"}


def test_english_story_skips_bengali_phonemes(monkeypatch):
    import app
    monkeypatch.setattr(app, "bengali_phonemes", lambda words: pytest.fail("must not run"))
    app.build_scene_config("A boy went home.", "voice.wav", 3.0, phonemes=True)


def test_landscape_captions_stay_below_the_feet():
    import render
    cfg = build_scene_config(STORY, "voice.wav", 6.0, aspect="16:9")
    scene = cfg["scenes"][0]
    bare = {**scene, "captions": []}
    size = (cfg["width"], cfg["height"])
    feet = int(next(o for o in scene["objects"] if o["type"] == "person")["y"])
    a = render.render_frame(cfg, scene, size, 1.0)
    b = render.render_frame(cfg, bare, size, 1.0)
    from PIL import ImageChops
    box = ImageChops.difference(a.convert("RGB"), b.convert("RGB")).getbbox()
    assert box[1] > feet


def test_phonemes_straddling_a_scene_cut_stay_valid(monkeypatch):
    import app
    import render
    # The cut at 4.02 s rounds down to frame 96 (4.0 s), so the last sound crosses it.
    monkeypatch.setattr(app, "bengali_phonemes", lambda words: [
        {"start": 3.9, "end": 4.015, "phoneme": "a"}, {"start": 4.02, "end": 6.4, "phoneme": "m"}])
    heard = [dict(w) for w in HEARD]
    heard[4]["start"] = 4.01
    cfg = app.build_scene_config(STORY, "voice.wav", 6.0, words=heard, phonemes=True)
    render.validate(cfg)



def test_streamlit_generator_passes_options_without_duplicate_arguments(monkeypatch):
    import app

    captured = {}

    def fake_build_scene_config(story, audio_path, duration, **kwargs):
        captured.update(kwargs)
        return {"story": story, "audio": audio_path, "duration": duration, "options": kwargs}

    monkeypatch.setattr(app, "build_scene_config", fake_build_scene_config)
    result = app.build_generator_config(
        "একটি বাংলা গল্প।", "/tmp/voice.wav", 12.5, "9:16", "#2563EB",
        "/tmp/font.ttf", "boy", "village", [{"word": "গল্প", "start": 0, "end": 1}],
        "none", "morning"
    )

    assert result["duration"] == 12.5
    assert captured == {
        "aspect": "9:16",
        "style": "Storybook",
        "shirt_color": "#2563EB",
        "font_path": "/tmp/font.ttf",
        "character": "boy",
        "environment": "village",
        "weather": None,
        "time_of_day": "morning",
        "words": [{"word": "গল্প", "start": 0, "end": 1}],
        "phonemes": True,
    }


def test_streamlit_generator_preserves_selected_weather(monkeypatch):
    import app

    captured = {}
    monkeypatch.setattr(
        app, "build_scene_config",
        lambda story, audio_path, duration, **kwargs: captured.update(kwargs) or {}
    )
    app.build_generator_config(
        "বৃষ্টি হচ্ছে।", "/tmp/voice.wav", 4, "16:9", "#2563EB",
        None, "girl", "river", None, "rain", "day"
    )
    assert captured["weather"] == "rain"



def test_transcribe_words_passes_story_prompt_to_whisper(monkeypatch):
    import app

    class Word:
        word = "বাংলা"
        start = 0.1
        end = 0.8

    class Segment:
        words = [Word()]

    class Model:
        def transcribe(self, path, **kwargs):
            assert path == "voice.wav"
            assert kwargs["language"] == "bn"
            assert kwargs["initial_prompt"] == "বাংলা গল্প"
            assert kwargs["word_timestamps"] is True
            assert kwargs["vad_filter"] is True
            return [Segment()], None

    monkeypatch.setattr(app, "_whisper", lambda model_size: Model())
    assert app.transcribe_words(
        "voice.wav", language="bn", initial_prompt="বাংলা গল্প"
    ) == [{"word": "বাংলা", "start": 0.1, "end": 0.8}]



def test_fallback_scene_cuts_keep_exact_total_frames_for_uneven_sentences():
    story = (
        "আমাদের গ্রামের নাম শালবন। "
        "ভোর হতেই রহিম চাচা গরু নিয়ে মাঠে গেলেন। "
        "পথে ছোট্ট ময়না দৌড়ে এসে বলল, চাচা, আপনার বাছুরটা নদীর পাড়ে কাদায় আটকে গেছে! "
        "রহিম চাচা ময়নাকে সঙ্গে নিয়ে বাছুরটাকে টেনে তুললেন। "
        "বাড়ি ফিরে চাচা হেসে বললেন, বিপদে যে পাশে দাঁড়ায়, সেই আসল আপনজন।"
    )
    cfg = build_scene_config(story, "voice.wav", 30.0)
    frames = [math.ceil(scene["duration"] * cfg["fps"]) for scene in cfg["scenes"]]
    assert frames == [sum(frames[:i + 1]) - sum(frames[:i]) for i in range(len(frames))]
    assert sum(frames) == 720
