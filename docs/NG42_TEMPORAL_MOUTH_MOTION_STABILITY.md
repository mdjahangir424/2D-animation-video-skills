# NG-42 — Temporal mouth-motion stability QA

## Purpose

Extend the decoded MP4 lip-sync diagnostics with a per-character temporal check over visibility-normalized mouth-pixel activity. NG-41 distinguishes higher-energy and quieter audio windows; NG-42 checks whether the observed mouth state changes over time in a plausible, non-frozen, non-flickering pattern.

## Behavior

- Convert each decoded mouth-activity sample into an open/closed proxy using an adaptive threshold.
- Use actual sample timestamps when measuring consecutive run durations.
- Report open and closed sample counts, state transition count/rate, longest open run and longest closed run.
- Flag prolonged open states, prolonged closed states, prolonged runs of both states, and unusually rapid alternation.
- Attach the result to each analyzable character in the existing rendered lip-sync JSON report.
- Preserve NG-35–NG-41 audio correlation, visibility, occlusion and speech-activity diagnostics.
- Keep the analyzer read-only; it never modifies the story, audio or animation.

## Review statuses

- `TEMPORAL_PATTERN_OBSERVED`: no configured duration or transition-rate heuristic was exceeded.
- `STUCK_OPEN_REVIEW` / `STUCK_CLOSED_REVIEW`: one mouth state persists beyond the configured run duration.
- `PROLONGED_MOUTH_STATE_REVIEW`: both open and closed runs exceed the duration threshold in the sampled interval.
- `RAPID_FLICKER_REVIEW`: the fraction of adjacent samples that change state exceeds the configured rate.
- `INSUFFICIENT_SAMPLES`: too few samples are available for a useful temporal assessment.

These are review signals, not automatic pass/fail proof of animation quality.

## Validation

Regression tests cover ordinary open/closed cycles, stuck-open and stuck-closed sequences, rapid flicker, timestamp-aware duration calculations, invalid input and integration into the decoded MP4 report. Python CI and the 1-minute E2E render/media-QA workflow are required before merge.

## Limitations

The open/closed mask is a threshold over renderer-specific mouth-pixel activity. Intentional held poses, stylized animation, sparse sampling, palette changes and residual visibility errors can trigger false positives. This does not identify phonemes, assess pronunciation or certify perceptual lip-sync. Review representative voiced MP4s with sound.

## Storage policy

Python tests remain enabled. Automated E2E video generation is limited to 1 minute; do not generate 5-minute MP4 artifacts unless explicitly requested.
