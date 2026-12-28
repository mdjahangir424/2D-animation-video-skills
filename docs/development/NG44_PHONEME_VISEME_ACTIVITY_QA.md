# NG-44 — Phoneme-to-Viseme Decoded Activity QA

## Purpose

Compare decoded MP4 mouth-pixel activity with the character's authored phoneme timeline after the renderer's phoneme-to-viseme mapping. This adds a visual activity-contrast check to the existing decoded audio, speech-activity, temporal-stability and turn-taking diagnostics.

## Report

When a character has a `phonemes` timeline, the `phoneme_activity` report contains:
- Visible samples mapped to open articulatory visemes and closed `REST`/`MBP` classes.
- Mouth-active rates for both classes and the adaptive activity threshold.
- A status: `PHONEME_ACTIVITY_PATTERN_OBSERVED`, `PHONEME_ACTIVITY_MISMATCH_REVIEW`, `INSUFFICIENT_PHONEME_SAMPLES`, or `NO_PHONEME_TIMELINE`.

Samples below 35% effective ROI visibility are excluded using the existing geometric and actor-pixel visibility estimates.

## Safety and compatibility

The check is read-only. It does not rewrite phoneme timing, viseme mapping, dialogue, audio or animation. Existing scene JSON and rendering behavior remain unchanged. Characters without a phoneme timeline receive `NO_PHONEME_TIMELINE`.

## Limitations

- Open/closed grouping is based on the renderer's broad viseme mapping; it does not compare exact rendered mouth-shape geometry.
- `REST` and `MBP` are treated as closed classes; bilabial closure may still produce a visible mouth line.
- Estimated or inaccurate phoneme timing, sparse sampling, occlusion, custom palettes and stylized held poses can trigger review or insufficient-sample statuses.
- This is not phoneme recognition, forced alignment, pronunciation scoring or perceptual lip-sync certification. Review voiced output with sound.

## Validation

Python regression tests cover open/closed activity contrast, mismatch conditions, missing/insufficient timelines, invalid inputs and decoded-report integration. The 1-minute E2E render is the only video-render CI target; no 5-minute MP4 artifact is generated.
