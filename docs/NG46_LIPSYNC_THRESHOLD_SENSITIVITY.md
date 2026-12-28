# NG-46 — Lip-sync threshold sensitivity QA

## Purpose

NG-46 measures how stable the NG-43 character turn-taking classification is when the relative decoded mouth-activity threshold changes within a small, documented range.

## Report

Each character's `turn_taking.threshold_sensitivity` object reports:
- The relative threshold factors evaluated (default: 0.10, 0.20, 0.30 and 0.40).
- The derived mouth-activity threshold at each factor.
- Mouth-active rates during and outside the authored speaking intervals.
- The classification at each factor.
- An overall `THRESHOLD_ROBUST` or `THRESHOLD_SENSITIVE_REVIEW` status.

The original NG-43 classification remains unchanged. Sensitivity is supporting evidence; it does not replace the primary diagnostic.

## Interpretation

- `THRESHOLD_ROBUST`: all evaluated thresholds produced the same turn-taking classification.
- `THRESHOLD_SENSITIVE_REVIEW`: at least two evaluated thresholds produced different classifications.
- `INSUFFICIENT_TURN_SAMPLES` or `NO_SPEAKING_INTERVALS`: there is not enough authored/visible evidence for the sweep.

A threshold-sensitive result is not automatically a lip-sync failure. It indicates that the heuristic conclusion depends on the selected mouth-activity threshold and needs inspection.

## Limitations

This is a deterministic sensitivity analysis over renderer-specific mouth-palette pixels and authored speaking intervals. It is not semantic face recognition, speaker diarization, speech recognition, phoneme recognition or perceptual lip-sync certification. It inherits NG-35–NG-43 visibility, palette and timing limitations.

## Validation

Regression tests cover robust separation, threshold-fragile classifications, insufficient samples, invalid settings and decoded-report integration. E2E rendering remains limited to 1 minute; no 5-minute MP4 artifacts are generated.
