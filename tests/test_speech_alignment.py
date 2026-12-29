import pytest

from speech_alignment import build_phoneme_timeline, phoneme_duration_weight
from lip_sync import phoneme_to_viseme, viseme_at


def test_word_is_split_into_ordered_phoneme_intervals():
    words = [{"start": 0.2, "end": 0.8, "word": "বাংলা"}]
    timeline = build_phoneme_timeline(words, lambda _: "b a ŋ l a")
    assert [item["phoneme"] for item in timeline] == ["b", "a", "ŋ", "l", "a"]
    assert timeline[0]["start"] == pytest.approx(0.2)
    assert timeline[-1]["end"] == pytest.approx(0.8)
    assert all(a["end"] <= b["start"] for a, b in zip(timeline, timeline[1:]))


def test_vowels_receive_more_time_than_short_stops():
    assert phoneme_duration_weight("a") > phoneme_duration_weight("k")
    timeline = build_phoneme_timeline(
        [{"start": 0, "end": 1, "word": "কা"}], lambda _: "k a"
    )
    assert timeline[1]["end"] - timeline[1]["start"] > (
        timeline[0]["end"] - timeline[0]["start"]
    )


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
    assert build_phoneme_timeline(
        [{"start": 0, "end": 0.5, "word": "…"}], lambda _: ""
    ) == []


def test_invalid_zero_duration_word_is_skipped():
    assert build_phoneme_timeline(
        [{"start": 0.5, "end": 0.5, "word": "কথা"}], lambda _: "k o tʰ a"
    ) == []


def test_overlapping_word_boundaries_do_not_make_timeline_go_backwards():
    words = [
        {"start": 0.0, "end": 0.4, "word": "এক"},
        {"start": 0.3, "end": 0.8, "word": "দুই"},
    ]
    timeline = build_phoneme_timeline(words, lambda _: "a b")
    assert all(a["end"] <= b["start"] for a, b in zip(timeline, timeline[1:]))


@pytest.mark.parametrize(("phone", "expected"), [
    ("t̪", "L"), ("d̪", "L"), ("t͡ʃ", "CH"), ("d͡ʒ", "CH"),
    ("pʰ", "MBP"), ("bʱ", "MBP"), ("ɐ", "AA"), ("ɒ", "O"),
])
def test_bengali_ipa_diacritics_and_affricates_map_to_visemes(phone, expected):
    assert phoneme_to_viseme(phone) == expected


def test_viseme_timeline_returns_correct_pose_for_ipa_phone():
    timeline = [{"start": 0.0, "end": 0.2, "phoneme": "t͡ʃ"}]
    assert viseme_at(0.1, timeline, blend=0)["viseme"] == "CH"

def test_unsorted_words_are_normalized_to_chronological_timeline():
    words = [
        {"start": 0.5, "end": 0.8, "word": "দুই"},
        {"start": 0.0, "end": 0.3, "word": "এক"},
    ]
    timeline = build_phoneme_timeline(words, lambda _: "a b")
    assert timeline[0]["word"] == "এক"
    assert timeline[-1]["word"] == "দুই"
    assert all(a["end"] <= b["start"] for a, b in zip(timeline, timeline[1:]))


def test_overlapping_words_are_clipped_without_zero_length_phones():
    words = [
        {"start": 0.0, "end": 0.6, "word": "প্রথম"},
        {"start": 0.4, "end": 0.9, "word": "দ্বিতীয়"},
    ]
    timeline = build_phoneme_timeline(words, lambda _: "a b c")
    assert timeline
    assert all(item["end"] > item["start"] for item in timeline)
    assert all(a["end"] <= b["start"] for a, b in zip(timeline, timeline[1:]))


def test_non_finite_and_malformed_word_timestamps_are_ignored():
    words = [
        {"start": float("nan"), "end": 0.5, "word": "ভুল"},
        {"start": 0.0, "end": float("inf"), "word": "ভুল"},
        {"start": "bad", "end": 0.5, "word": "ভুল"},
        {"start": 0.1, "end": 0.4, "word": "ঠিক"},
    ]
    timeline = build_phoneme_timeline(words, lambda _: "a")
    assert len(timeline) == 1
    assert timeline[0]["word"] == "ঠিক"


def test_estimated_timeline_has_traceable_ids_and_explicit_provenance():
    timeline = build_phoneme_timeline(
        [{"start": 0.0, "end": 0.5, "word": "আমি"}], lambda _: "a m i"
    )
    assert [item["phone_id"] for item in timeline] == [
        "phone-0001-0001", "phone-0001-0002", "phone-0001-0003"
    ]
    assert {item["word_id"] for item in timeline} == {"word-0001"}
    assert {item["timing_source"] for item in timeline} == {"estimated"}
    assert all(item["speaker_id"] is None for item in timeline)


def test_timeline_preserves_word_and_speaker_metadata_when_available():
    timeline = build_phoneme_timeline(
        [{"start": 0.0, "end": 0.5, "word": "আমি", "speaker_id": "রাহিম"}],
        lambda _: "a m"
    )
    assert all(item["speaker_id"] == "রাহিম" for item in timeline)
