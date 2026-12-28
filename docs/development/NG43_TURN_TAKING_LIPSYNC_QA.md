# NG-43 — Character Turn-Taking Lip-Sync QA

## Purpose

Detect visible mouth activity outside a character's authored speaking intervals in the decoded MP4. This adds a turn-ownership signal to the existing decoded mouth/audio, speech-activity and temporal-stability diagnostics.

## Report

Each analyzable character/scene includes a `turn_taking` object with:
- Visible samples inside and outside authored speaking intervals.
- Mouth-active rate during speaking and outside speaking.
- The adaptive mouth activity threshold.
- A status: `TURN_PATTERN_OBSERVED`, `OFF_TURN_MOUTH_ACTIVITY_REVIEW`, `INSUFFICIENT_TURN_SAMPLES`, or `NO_SPEAKING_INTERVALS`.

Samples with less than 35% effective ROI visibility are excluded using the existing geometric and actor-pixel visibility estimates.

## Safety and compatibility

The check is read-only. It does not rewrite dialogue, audio, speaker attribution, or animation. Existing scene JSON and rendering behavior remain unchanged.

## Limitations

- Depends on accurate authored `speaking` intervals; it does not infer who is speaking.
- Uses renderer-specific mouth-palette pixel activity, not semantic facial analysis.
- Intentional idle mouth motion, stylized held poses, short turns, occlusion, or incomplete metadata may cause review or insufficient-sample statuses.
- It is not speaker diarization, speech recognition, phoneme recognition, or perceptual lip-sync certification. Review voiced output with sound.

## Validation

Python regression tests cover normal turn-taking, off-turn activity, missing/insufficient intervals, invalid values and decoded-report integration. The 1-minute E2E render is the only video-render CI target; no 5-minute MP4 artifact is generated.
