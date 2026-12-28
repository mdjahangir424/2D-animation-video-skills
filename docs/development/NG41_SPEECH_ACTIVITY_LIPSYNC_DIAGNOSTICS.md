# NG-41 — Speech-activity-aware decoded lip-sync diagnostics

## Purpose

Extend NG-35–NG-40's decoded MP4 analysis with a per-character check that distinguishes mouth activity during higher-energy dialogue windows from mouth activity during quieter pauses inside authored speaking intervals.

## Behavior

- Reuse decoded audio RMS and visibility-normalized decoded mouth-pixel activity from the existing analyzer.
- Derive an adaptive audio-energy threshold from the observed samples, with a configurable internal floor, to classify voiced-proxy and quiet windows.
- Derive a mouth-activity threshold from the observed mouth-pixel activity range.
- Report voiced/quiet sample counts, mouth-active rates in both classes, missed mouth activity during higher-energy windows, and unnecessary mouth activity during quieter windows.
- Preserve the existing cross-correlation, camera/head-motion projection, geometric occlusion and NG-40 pixel-visibility metrics.
- Keep the analyzer read-only; it reports review evidence and never changes the story, voice track or animation.

## Validation

Regression tests cover a clear voiced/quiet contrast, mouth movement during quiet windows, insufficient quiet samples, malformed inputs and report integration with a synthetic decoded MP4. Python CI and the 1-minute E2E render/media-QA workflow are required before merge.

## Limitations

Audio RMS is an energy proxy, not a trained voice-activity detector. Background music, ambience, low-volume speech, compression and overlapping speakers can alter the voiced/quiet split. The mouth mask remains renderer-palette-specific. These diagnostics do not identify phonemes, judge pronunciation or certify perceptual lip-sync; representative voiced renders still require human review with sound.

## Storage policy

Python tests remain enabled. Automated E2E video generation is limited to 1 minute; 5-minute MP4 artifacts must not be generated unless the user explicitly requests them.
