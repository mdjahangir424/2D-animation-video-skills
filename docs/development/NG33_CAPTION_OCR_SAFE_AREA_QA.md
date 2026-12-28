# NG-33 — Caption OCR & Safe-Area Visual QA

## Purpose
Add an optional OCR pass over timestamp-sampled MP4 frames. It records recognized text and pixel bounding boxes, flags boxes outside a configurable safe-area inset, and creates an annotated contact sheet plus a JSON report.

## Run
Install FFmpeg and Tesseract OCR separately. Tesseract must include the requested language data; Bengali commonly uses `ben` and English uses `eng`.

```bash
python qa/caption_ocr_safe_area.py output.mp4 --languages eng+ben \
  --sample-interval 1 --safe-margin 0.05 \
  --contact-sheet artifacts/caption-ocr-overlay.png \
  --report artifacts/caption-ocr-report.json
```

The default safe margin is 5% on each edge. OCR confidence below 35 is ignored. Adjust sampling and margin for the target delivery specification.

## Capability behavior
- Tesseract missing: `status=ocr_unavailable`, warning `TESSERACT_UNAVAILABLE`, no fabricated OCR results.
- Requested language model missing: `status=ocr_unavailable` with the missing language codes.
- Frame/OCR/report failure: explicit `processing_error` or `invalid_configuration`.
- No recognized text in sampled frames: `completed_no_text_detected`; this is not proof that captions are absent from the full video.
- Recognized boxes outside the frame or configured safe area are reported with timestamp, text and pixel coordinates.

## Limitations
This is sampled OCR, not exhaustive subtitle extraction. Recognition quality depends on contrast, font, motion blur, animation, resolution and Tesseract language data. Bengali OCR is only available when the local Tesseract installation actually provides `ben`. A green safe-area outline in the contact sheet is a geometric guide, not a broadcast-standard certification. Human review remains required for readability, line breaks, timing and intentional title treatments.

CI tests deterministic geometry and explicit missing-engine behavior. CI does not install or claim to validate Bengali Tesseract language data.
