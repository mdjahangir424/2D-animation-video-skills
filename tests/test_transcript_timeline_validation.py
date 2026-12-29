import pytest

from transcript_timeline_validation import (
    normalize_transcript_token,
    validate_transcript_timeline,
)


def words():
    return [
        {"word_id": "w1", "word": "আমি", "start": 0.1, "end": 0.4},
        {"word_id": "w2", "word": "যাই", "start": 0.5, "end": 0.8},
    ]


def phones():
    return [
        {"phone_id": "p1", "word_id": "w1", "word": "আমি", "start": 0.1, "end": 0.25},
        {"phone_id": "p2", "word_id": "w1", "word": "আমি", "start": 0.25, "end": 0.4},
        {"phone_id": "p3", "word_id": "w2", "word": "যাই", "start": 0.5, "end": 0.8},
    ]


def test_valid_inventory_and_phone_links_pass():
    report = validate_transcript_timeline(words(), phones(), 1.0)
    assert report["result"] == "PASS"
    assert report["transcript_word_count"] == 2
    assert report["phoneme_count"] == 3


def test_unknown_and_missing_word_links_fail():
    items = phones()
    items[0]["word_id"] = "missing"
    items[1].pop("word_id")
    report = validate_transcript_timeline(words(), items)
    assert report["result"] == "FAIL"
    assert any("unknown transcript word_id" in error for error in report["errors"])
    assert any("has no word_id" in error for error in report["errors"])


def test_duplicate_or_missing_inventory_ids_fail():
    items = words()
    items[1]["word_id"] = "w1"
    report = validate_transcript_timeline(items)
    assert any("Duplicate transcript word_id" in error for error in report["errors"])


@pytest.mark.parametrize("value", [-0.01, 1.01, float("nan"), float("inf"), "0.5", True])
def test_invalid_confidence_values_fail(value):
    item = words()
    item[0].update(confidence=value, confidence_source="asr", confidence_meaning="producer score")
    report = validate_transcript_timeline(item)
    assert report["result"] == "FAIL"
    assert any("confidence must be" in error for error in report["errors"])


def test_confidence_requires_source_and_meaning():
    item = words()
    item[0]["confidence"] = 0.8
    report = validate_transcript_timeline(item)
    assert any("requires confidence_source" in error for error in report["errors"])
    assert any("requires confidence_meaning" in error for error in report["errors"])


def test_valid_confidence_is_reported_without_probability_claim():
    item = words()
    item[0].update(confidence=0.82, confidence_source="whisper", confidence_meaning="model-reported token score")
    report = validate_transcript_timeline(item)
    assert report["result"] == "PASS"
    assert report["confidence_score_count"] == 1
    assert "not_calibration" in report["claim"]


def test_word_and_phone_intervals_must_fit_media_duration():
    item = words()
    phone_items = phones()
    phone_items[-1]["end"] = 1.2
    report = validate_transcript_timeline(item, phone_items, 1.0)
    assert report["result"] == "FAIL"
    assert any("Transcript word" in error and "exceeds media duration" in error for error in report["errors"]) is False
    assert any("Phoneme 'p3' exceeds media duration" in error for error in report["errors"])


def test_invalid_media_duration_fails():
    report = validate_transcript_timeline(words(), media_duration_seconds=float("nan"))
    assert any("positive finite number" in error for error in report["errors"])


def test_phone_word_text_mismatch_fails():
    item = phones()
    item[0]["word"] = "ভুল"
    report = validate_transcript_timeline(words(), item)
    assert any("word text does not match" in error for error in report["errors"])


def test_bengali_unicode_canonical_equivalence_matches():
    item = words()
    item[0]["word"] = "ড়"
    phone_items = phones()
    phone_items[0]["word"] = "ড\u09bc"
    phone_items[1]["word"] = "ড\u09bc"
    report = validate_transcript_timeline(item, phone_items)
    assert report["result"] == "PASS"
    assert report["token_normalization"] == "unicode_nfc_and_whitespace_collapse"


def test_token_comparison_collapses_surrounding_and_repeated_whitespace():
    item = words()
    item[0]["word"] = "  আমি  "
    phone_items = phones()
    phone_items[0]["word"] = "\tআমি   "
    report = validate_transcript_timeline(item, phone_items)
    assert report["result"] == "PASS"


def test_token_normalization_does_not_rewrite_spelling_or_strip_punctuation():
    assert normalize_transcript_token("আমি,") != normalize_transcript_token("আমি")
    assert normalize_transcript_token("ড়") != normalize_transcript_token("র")
    item = words()
    phone_items = phones()
    phone_items[0]["word"] = "আমি,"
    report = validate_transcript_timeline(item, phone_items)
    assert any("word text does not match" in error for error in report["errors"])
