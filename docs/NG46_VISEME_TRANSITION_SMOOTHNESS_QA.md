# NG-46 — Viseme Transition Smoothness QA

## Purpose
Review decoded MP4 mouth-palette bounding-box shape changes at adjacent authored phoneme-to-viseme transitions. The check uses timestamped width/height ratios from visible mouth ROIs and measures the mean absolute log-ratio change between consecutive samples whose expected viseme labels differ.

## Report
Each character with a phoneme timeline receives `viseme_transition_smoothness`: transition count, reviewed count, abrupt count/rate, mean log-shape jump, configured jump/gap thresholds, transition details and status. Samples below 35% effective ROI visibility are excluded. Same-viseme pairs and pairs separated by more than 0.20 seconds are ignored. At least three transitions are required. More than 25% above the configured log-shape jump threshold produces `ABRUPT_VISEME_TRANSITION_REVIEW`; otherwise the status is `TRANSITION_SMOOTHNESS_PATTERN_OBSERVED`. Missing and insufficient data are reported separately.

## Limitations
This is a renderer-specific mouth-palette bounding-box heuristic, not semantic segmentation or perceptual motion analysis. Sparse frame sampling, compression, palette changes, ROI projection, occlusion, intentional expressive poses and authored viseme timing can affect the result. A shape jump is a review signal, not proof of a bad animation; the metric does not certify phoneme accuracy or perceptual lip-sync.

## Compatibility and validation
Read-only. It does not change story data, phoneme timing, viseme mapping, audio or animation. Regression tests cover gradual transitions, abrupt transitions, ignored same-pose/large-gap pairs, missing timelines and invalid data. CI video rendering remains limited to the 1-minute target; no 5-minute video is generated.
