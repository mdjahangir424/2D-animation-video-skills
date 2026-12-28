# NG-45 — Viseme Shape Accuracy QA

## Purpose
Compare decoded MP4 mouth-palette bounding-box width and height with the renderer's authored viseme geometry profile at sampled phoneme timestamps. This extends NG-44's open/closed activity contrast with a coarse shape check.

## Report
Each character with a phoneme timeline receives `viseme_shape` diagnostics: visible sample count, matched count, match rate, mean log-shape error, tolerance and status (`VISEME_SHAPE_PATTERN_OBSERVED`, `VISEME_SHAPE_MISMATCH_REVIEW`, `INSUFFICIENT_SHAPE_SAMPLES`, or `NO_PHONEME_TIMELINE`). Samples below 35% effective ROI visibility are excluded.

## Limitations
This is a renderer-specific palette bounding-box heuristic, not semantic mouth segmentation. Compression, custom palettes, ROI projection, occlusion, held poses and small mouth features can affect results. It does not verify exact contours, teeth/tongue detail, phoneme recognition, pronunciation or perceptual lip-sync. Review decoded video with audio.

## Compatibility and validation
Read-only; no story, phoneme timing, viseme mapping, audio or animation changes. Regression tests cover feature extraction, expected-geometry matches, mismatch, missing timelines and invalid features. CI video rendering remains limited to the 1-minute target; no 5-minute video is produced.
