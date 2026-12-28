# NG-50 — Viseme hold stability QA

## Purpose

Measure whether decoded mouth geometry remains consistent during contiguous authored viseme holds, rather than only checking the initial response to a viseme change.

## Report

Each character receives a `viseme_hold_stability` object with candidate/evaluated run counts, short-run/low-visibility/missing-shape exclusions, per-run sample count and duration, mean and maximum log-shape error, error drift, match rate, and a stability status.

A run is formed from consecutive samples with the same authored viseme. Large timestamp gaps split runs. Runs require enough visible decoded samples to be evaluated.

## Interpretation and limitations

This is a read-only renderer-specific mouth-palette bounding-box heuristic. It can flag shape mismatch or drift during a hold, but cannot establish semantic mouth recognition, acoustic phoneme correctness, forced alignment, or perceptual lip-sync. Sampling resolution, ROI projection, occlusion, palette variation, and stylized held poses affect results. A stable hold is not automatically a correct pronunciation or animation.

## Validation

- Unit tests cover stable runs, within-run drift, visibility/missing-shape exclusions, invalid inputs, and report integration.
- Python CI and the 1-minute end-to-end render/media-QA workflow are required on the exact PR head.
- No 5-minute MP4 artifacts are generated.
