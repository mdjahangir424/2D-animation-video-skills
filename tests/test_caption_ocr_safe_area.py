"""Deterministic tests for NG-33 caption box and OCR capability reporting."""
from pathlib import Path

from PIL import Image

import caption_ocr_safe_area as qa


def test_caption_inside_safe_area_has_no_warning():
    result = qa.evaluate_caption_boxes(
        [{"text": "Hello", "confidence": 90, "x": 100, "y": 100, "width": 120, "height": 30}],
        1280, 720,
    )
    assert result["words"][0]["violations"] == []
    assert result["warnings"] == []


def test_caption_outside_safe_area_is_reported():
    result = qa.evaluate_caption_boxes(
        [{"text": "বাংলা", "confidence": 88, "x": 5, "y": 680, "width": 150, "height": 25}],
        1280, 720, safe_margin=0.05,
    )
    assert "outside_safe_area" in result["words"][0]["violations"]
    assert len(result["warnings"]) == 1


def test_caption_clipped_off_screen_is_reported():
    result = qa.evaluate_caption_boxes(
        [{"text": "clipped", "confidence": 95, "x": 1180, "y": 20, "width": 150, "height": 40}],
        1280, 720,
    )
    assert "clipped_or_off_screen" in result["words"][0]["violations"]


def test_low_confidence_and_empty_words_are_ignored():
    result = qa.evaluate_caption_boxes([
        {"text": "noise", "confidence": 10, "x": 10, "y": 10, "width": 30, "height": 10},
        {"text": "  ", "confidence": 99, "x": 10, "y": 10, "width": 30, "height": 10},
    ], 640, 360)
    assert result["words"] == []


def test_invalid_frame_dimensions_and_safe_margin_rejected():
    import pytest
    with pytest.raises(ValueError):
        qa.evaluate_caption_boxes([], 0, 360)
    with pytest.raises(ValueError):
        qa.evaluate_caption_boxes([], 640, 360, safe_margin=0.5)


def test_missing_tesseract_is_explicitly_unavailable(monkeypatch, tmp_path):
    video = tmp_path / "sample.mp4"
    video.write_bytes(b"not a real video")
    monkeypatch.setattr(qa.shutil, "which", lambda _: None)
    report = qa.audit_caption_safe_area(video)
    assert report["status"] == "ocr_unavailable"
    assert report["passed"] is False
    assert report["frames"] == []
    assert "TESSERACT_UNAVAILABLE" in report["warnings"]


def test_overlay_contact_sheet_contains_safe_area_and_word_boxes(tmp_path):
    frame = Image.new("RGB", (320, 180), "white")
    audit = qa.evaluate_caption_boxes(
        [{"text": "Text", "confidence": 90, "x": 80, "y": 130, "width": 100, "height": 20}],
        320, 180,
    )
    output = qa._write_overlay([(0.0, frame, audit)], tmp_path / "overlay.png", 0.05)
    assert Path(output).is_file()
