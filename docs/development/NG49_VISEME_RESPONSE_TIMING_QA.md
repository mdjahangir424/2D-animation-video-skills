# NG-49 — Viseme response timing QA

## Purpose

Estimate whether decoded mouth geometry begins to resemble a newly authored viseme after an authored viseme-class change, and how long that response takes at the analyzer's sampling resolution.

## Report

Each character receives a `viseme_response_timing` object with:
- candidate and evaluated transition counts;
- exclusions for low visibility, large timestamp gaps, and missing shapes;
- per-transition previous/new viseme, sampled anchor time, response delay, and status;
- mean and maximum observed response delay;
- `VISEME_RESPONSE_TIMING_OBSERVED`, `VISEME_RESPONSE_TIMING_REVIEW`, `INSUFFICIENT_VISIBLE_TRANSITIONS`, `NO_VISEME_TRANSITIONS`, or `NO_PHONEME_TIMELINE`.

A response is observed when a visible decoded shape within the configured response window is geometrically closer to the new class profile than to the previous class profile.

## Interpretation and limitations

The timing anchor is the first decoded sample carrying the new authored class, not the exact unsampled phoneme boundary. Therefore the reported delay is quantized by the MP4 sampling interval and is a conservative diagnostic, not sub-frame timing.

The feature compares renderer-specific mouth-palette bounding-box geometry against authored viseme profiles. It does not recognize acoustic phonemes, validate pronunciation, perform forced alignment, or certify perceptual lip-sync. Palette variation, stylized poses, ROI error, occlusion, and sparse sampling can affect the result.

## Validation

- Unit/regression tests cover immediate and delayed shape response, unobserved response, visibility and timestamp-gap exclusions, missing timelines, invalid inputs, and analyzer integration.
- Python CI and the 1-minute end-to-end render/media-QA workflow are required on the exact PR head.
- No 5-minute MP4 render artifacts are generated.
