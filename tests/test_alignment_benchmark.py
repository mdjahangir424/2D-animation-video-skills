import json
import subprocess
import sys
from pathlib import Path

import pytest

from alignment_benchmark import evaluate_alignment, evaluate_tier


def fixture():
    reference = {
        "reference_id": "bn-gold-001",
        "words": [
            {"id": "w1", "word": "আমি", "start": 0.10, "end": 0.42},
            {"id": "w2", "word": "যাই", "start": 0.50, "end": 0.82},
        ],
        "phonemes": [
            {"id": "p1", "phoneme": "a", "start": 0.10, "end": 0.24},
            {"id": "p2", "phoneme": "m", "start": 0.24, "end": 0.42},
            {"id": "p3", "phoneme": "dʒ", "start": 0.50, "end": 0.66},
            {"id": "p4", "phoneme": "a", "start": 0.66, "end": 0.82},
        ],
    }
    hypothesis = {
        "aligner": "fixture-aligner",
        "words": [
            {"id": "w1", "word": "আমি", "start": 0.11, "end": 0.41},
            {"id": "w2", "word": "যাই", "start": 0.51, "end": 0.83},
        ],
        "phonemes": [
            {"id": "p1", "phoneme": "a", "start": 0.11, "end": 0.24},
            {"id": "p2", "phoneme": "m", "start": 0.24, "end": 0.41},
            {"id": "p3", "phoneme": "dʒ", "start": 0.51, "end": 0.66},
            {"id": "p4", "phoneme": "a", "start": 0.66, "end": 0.83},
        ],
    }
    return reference, hypothesis


def test_good_alignment_passes_with_low_boundary_error():
    reference, hypothesis = fixture()
    report = evaluate_alignment(reference, hypothesis)
    assert report["result"] == "PASS"
    assert report["words"]["coverage"] == 1.0
    assert report["phonemes"]["coverage"] == 1.0
    assert report["phonemes"]["boundary_mae_seconds"] < 0.02


def test_missing_phone_fails_coverage_gate():
    reference, hypothesis = fixture()
    hypothesis["phonemes"].pop()
    report = evaluate_alignment(reference, hypothesis)
    assert report["result"] == "FAIL"
    assert report["phonemes"]["coverage"] == 0.75
    assert any("phonemes coverage" in error for error in report["errors"])


def test_bad_boundaries_are_quantified_not_hidden():
    reference, hypothesis = fixture()
    hypothesis["words"][0]["start"] = 0.30
    report = evaluate_alignment(reference, hypothesis, boundary_tolerance=0.05)
    assert report["words"]["boundary_within_tolerance_rate"] < 1.0
    assert report["words"]["boundary_mae_seconds"] > 0.05
    assert report["result"] == "FAIL"
    assert any("boundary accuracy" in error for error in report["errors"])


def test_report_includes_signed_bias_duration_iou_and_worst_examples():
    reference, hypothesis = fixture()
    report = evaluate_alignment(reference, hypothesis)
    words = report["words"]

    assert words["signed_start_bias_seconds"] == 0.01
    assert words["signed_end_bias_seconds"] == 0.0
    assert words["duration_mae_seconds"] == 0.02
    assert words["mean_interval_iou"] > 0.93
    assert len(words["worst_boundary_examples"]) == 2
    assert words["worst_boundary_examples"][0]["id"] in {"w1", "w2"}
    assert words["worst_boundary_examples"][0]["interval_iou"] < 1.0


def test_interval_iou_reports_non_overlapping_candidate():
    reference, hypothesis = fixture()
    hypothesis["words"][0]["start"] = 0.8
    hypothesis["words"][0]["end"] = 0.9
    report = evaluate_alignment(reference, hypothesis)
    first = next(item for item in report["words"]["worst_boundary_examples"] if item["id"] == "w1")
    assert first["interval_iou"] == 0.0
    assert first["duration_error_seconds"] == 0.22


def test_label_mismatch_is_reported():
    reference, hypothesis = fixture()
    hypothesis["phonemes"][0]["phoneme"] = "m"
    report = evaluate_alignment(reference, hypothesis)
    assert report["result"] == "FAIL"
    assert report["phonemes"]["label_mismatches"][0]["id"] == "p1"


def test_invalid_hypothesis_interval_fails():
    reference, hypothesis = fixture()
    hypothesis["words"][0]["end"] = hypothesis["words"][0]["start"]
    report = evaluate_alignment(reference, hypothesis)
    assert report["result"] == "FAIL"
    assert report["words"]["invalid_hypothesis_ids"] == ["w1"]


def test_duplicate_explicit_ids_are_rejected():
    reference, hypothesis = fixture()
    hypothesis["words"][1]["id"] = "w1"
    with pytest.raises(ValueError, match="unique"):
        evaluate_tier(reference["words"], hypothesis["words"])


def test_empty_reference_has_zero_coverage():
    report = evaluate_tier([], [])
    assert report["coverage"] == 0.0
    assert report["boundary_mae_seconds"] is None


def test_unexpected_hypothesis_interval_fails():
    reference, hypothesis = fixture()
    hypothesis["phonemes"].append(
        {"id": "p-extra", "phoneme": "s", "start": 0.83, "end": 0.90}
    )
    report = evaluate_alignment(reference, hypothesis)
    assert report["result"] == "FAIL"
    assert report["phonemes"]["unexpected_ids"] == ["p-extra"]


def test_invalid_gold_reference_fails_benchmark():
    reference, hypothesis = fixture()
    reference["words"][0]["end"] = reference["words"][0]["start"]
    report = evaluate_alignment(reference, hypothesis)
    assert report["result"] == "FAIL"
    assert report["words"]["invalid_reference_ids"] == ["w1"]


def test_cli_writes_valid_json_report(tmp_path):
    reference, hypothesis = fixture()
    gold = tmp_path / "gold.json"
    candidate = tmp_path / "candidate.json"
    report_path = tmp_path / "report.json"
    gold.write_text(json.dumps(reference, ensure_ascii=False), encoding="utf-8")
    candidate.write_text(json.dumps(hypothesis, ensure_ascii=False), encoding="utf-8")
    script = Path(__file__).resolve().parents[1] / "voice" / "alignment_benchmark.py"
    subprocess.run(
        [sys.executable, str(script), str(gold), str(candidate), "-o", str(report_path)],
        check=True, capture_output=True, text=True,
    )
    assert json.loads(report_path.read_text(encoding="utf-8"))["result"] == "PASS"
