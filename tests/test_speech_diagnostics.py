import csv
import io

from speech_diagnostics import diagnose_timeline, export_review_timeline


WORDS = [
    {"word": "আমি", "start": 0.0, "end": 0.4},
    {"word": "যাই", "start": 0.5, "end": 0.9},
]
PHONES = [
    {"word": "আমি", "phoneme": "a", "start": 0.0, "end": 0.2, "speaker_id": "rahim"},
    {"word": "আমি", "phoneme": "m", "start": 0.2, "end": 0.4, "speaker_id": "rahim"},
    {"word": "যাই", "phoneme": "dʒ", "start": 0.5, "end": 0.7, "speaker_id": "rahim"},
    {"word": "যাই", "phoneme": "a", "start": 0.7, "end": 0.9, "speaker_id": "rahim"},
]


def test_diagnostics_report_full_word_coverage_and_speaker():
    report = diagnose_timeline(WORDS, PHONES, duration=1.0)
    assert report["word_coverage"] == 1.0
    assert report["speakers"] == {"rahim": 4}
    assert report["overlap_count"] == 0
    assert report["review_required"] is False


def test_diagnostics_flag_overlap_and_audio_overrun():
    phones = [dict(PHONES[0]), dict(PHONES[1])]
    phones[1]["start"] = 0.1
    phones[1]["end"] = 1.2
    report = diagnose_timeline(WORDS[:1], phones, duration=1.0)
    assert report["overlap_count"] == 1
    assert report["outside_duration_count"] == 1
    assert report["review_required"] is True


def test_diagnostics_flag_missing_word_coverage():
    report = diagnose_timeline(WORDS, PHONES[:1], duration=1.0)
    assert report["word_coverage"] == 0.5
    assert any("coverage" in warning.lower() for warning in report["warnings"])


def test_diagnostics_ignore_invalid_intervals_but_report_them():
    invalid = [{"word": "ভুল", "start": float("nan"), "end": 1.0}]
    report = diagnose_timeline(invalid, [], duration=2.0)
    assert report["valid_word_count"] == 0
    assert report["review_required"] is True


def test_review_csv_contains_viseme_and_speaker_attribution():
    content = export_review_timeline(WORDS[:1], PHONES[:2])
    rows = list(csv.DictReader(io.StringIO(content)))
    phone_rows = [row for row in rows if row["kind"] == "phoneme"]
    assert [row["viseme"] for row in phone_rows] == ["AA", "MBP"]
    assert all(row["speaker_id"] == "rahim" for row in phone_rows)
