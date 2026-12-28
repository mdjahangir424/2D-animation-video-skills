# NG-32 — Automated Visual Regression Testing

## Included
- Compare a newly rendered MP4 against a previously approved reference MP4.
- Sample both videos at the same configurable interval and compare timestamp-aligned frames.
- Report mean absolute pixel error and the ratio of pixels whose grayscale difference exceeds a configurable threshold.
- Flag a sampled frame only when both configured difference thresholds are exceeded, reducing sensitivity to small encoder noise.
- Fail safely when either input is missing, frame sampling fails, or the sampled frame counts/dimensions differ.
- Generate a side-by-side reference/candidate contact sheet and a machine-readable JSON report.

## Usage

```bash
python qa/visual_regression_compare.py approved_reference.mp4 candidate.mp4 \
  --sample-interval 1 \
  --contact-sheet artifacts/regression-comparison.png \
  --report artifacts/regression-report.json
```

The reference MP4 must be an approved render created with the same scene, renderer settings, dimensions, frame rate, and encoding pipeline as the candidate. Store and version approved references outside transient CI workspaces (for example, as reviewed project fixtures or release artifacts). Update a baseline only after a human reviews and accepts the visual change.

## Validation
Tests cover identical renders, deliberately changed renders, different sample counts, missing inputs, invalid configuration, and comparison-sheet generation. CI uses generated synthetic videos; it does not silently approve or replace a production reference baseline.

## Limitations
This is sampled grayscale pixel-difference QA, not perceptual or semantic image understanding. It can flag intentional art changes and may miss brief changes between sample points. Codec, resolution, crop, color, and renderer changes can affect results. Review the side-by-side sheet and watch the final video before accepting a baseline. This does not perform OCR, character identity recognition, or motion-quality evaluation.
