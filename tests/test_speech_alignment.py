import pytest

from speech_alignment import build_phoneme_timeline


def test_word_is_split_into_ordered_phoneme_intervals():
    words = [{"start": 0.2, "end": 0.8, "word": "বাংলা"}]
    timeline = build_phoneme_timeline(words, lambda _: "b a ŋ l a")
    assert [item["phoneme"] for item in timeline] == ["b", "a", "ŋ", "l", "a"]
    assert timeline[0]["start"] == pytest.approx(0.2)
    assert timeline[-1]["end"] == pytest.approx(0.8)
    assert all(a["end"] <= b["start"] for a, b in zip(timeline, timeline[1:]))


def test_multiple_words_keep_word_labels_and_timing_order():
    words = [
        {"start": 0.0, "end": 0.2, "word": "আমি"},
        {"start": 0.3, "end": 0.7, "word": "ভালো"},
    ]
    timeline = build_phoneme_timeline(words, lambda word: "a m i" if word == "আমি" else "bʱ a l o")
    assert timeline[0]["word"] == "আমি"
    assert timeline[-1]["word"] == "ভালো"
    assert timeline[0]["start"] == 0
    assert timeline[-1]["end"] == pytest.approx(0.7)


def test_empty_pronunciation_is_skipped():
    timeline = build_phoneme_timeline(
        [{"start": 0, "end": 0.5, "word": "…"}], lambda _: ""
    )
    assert timeline == []


def test_invalid_zero_duration_word_is_skipped():
    timeline = build_phoneme_timeline(
        [{"start": 0.5, "end": 0.5, "word": "কথা"}], lambda _: "k o tʰ a"
    )
    assert timeline == []


def test_overlapping_word_boundaries_do_not_make_timeline_go_backwards():
    words = [
        {"start": 0.0, "end": 0.4, "word": "এক"},
        {"start": 0.3, "end": 0.8, "word": "দুই"},
    ]
    timeline = build_phoneme_timeline(words, lambda _: "a b")
    assert all(a["end"] <= b["start"] for a, b in zip(timeline, timeline[1:]))
