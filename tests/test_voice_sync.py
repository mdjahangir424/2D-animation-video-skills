import math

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
