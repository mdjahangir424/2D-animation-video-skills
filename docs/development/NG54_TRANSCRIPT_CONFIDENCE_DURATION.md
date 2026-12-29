# NG-54 — Transcript inventory, confidence metadata and media bounds

## Goal

Add a backward-compatible, read-only validation layer that checks phoneme-to-word references against a canonical transcript inventory, validates producer-defined confidence metadata, and prevents timed transcript/phoneme intervals from extending beyond known media duration.

## Additive schema

- Scene-level `transcript_words`: array of objects containing unique `word_id`, non-empty `word`, and finite positive `start`/`end) seconds.
- Optional `confidence`: finite numeric score in the inclusive range 0–1. When present it must include non-empty `confidence_source` and `confidence_meaning` strings. The score remains producer-defined; it is not assumed to be a calibrated probability and is not compared across providers.
- Optional scene-level `media_duration_seconds`: positive finite duration in seconds. When supplied, every canonical word and phoneme interval must end at or before this bound.
- Phoneme entries link to the inventory through `word_id`; when their optional `word` text is present it must match the canonical token.

## QA behavior

- Validate duplicate/missing word IDs, empty tokens, malformed intervals, unknown/missing phoneme word references, mismatched token text, malformed confidence values/metadata, and media-duration overruns.
- Keep the check read-only. Never repair timestamps, rewrite transcripts, or synthesize confidence scores.
- Run the inventory check only when the additive scene-level inventory or duration field is supplied. Existing scenes without these fields retain their legacy QA behavior.
- Keep all CI fixtures synthetic. Human recordings, personal identifiers, consent records and local reports remain governed by NG-52.

## Acceptance

- Unit tests cover valid inventories, broken word references, duplicate IDs, confidence bounds and required metadata, media-duration overruns, and token mismatches.
- Regression tests verify legacy scenes remain unchanged and scene QA reports NG-54 results when metadata is present.
- Python CI plus existing E2E render, capped at 60 seconds. No 5-minute MP4 artifacts.

## Limitations

- Confidence is a producer-defined score with declared meaning, not a calibrated probability or cross-model quality metric.
- Duration validation proves only that authored intervals fit the declared duration; it does not verify the audio's true duration or alignment accuracy.
- Word matching is exact string matching; normalization, punctuation equivalence and Bengali orthographic variants remain outside this milestone.
