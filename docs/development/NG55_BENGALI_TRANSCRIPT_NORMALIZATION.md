# NG-55 — Bengali transcript token normalization

## Goal

Make canonical transcript-to-phoneme word-text comparisons robust to Unicode canonical-equivalent spellings and incidental whitespace, without silently rewriting Bengali words or treating orthographic variants as interchangeable.

## Normalization contract

- Apply Unicode NFC canonical normalization before token comparisons.
- Collapse runs of Unicode whitespace and trim leading/trailing whitespace.
- Preserve punctuation, Bengali spelling, vowel signs, conjunct choices and other orthographic distinctions.
- Do not transliterate, stem, case-fold, remove diacritics, strip punctuation, or normalize visually similar but distinct Bengali characters.
- Keep authored transcript and phoneme data unchanged; normalization is comparison-only.
- Report the applied normalization policy in the validation result.

## Compatibility and safety

- Preserve the existing validator API and legacy scene behavior.
- Continue to validate IDs, timing, confidence metadata and media-duration bounds as before.
- Keep all fixtures synthetic. Human voice assets and consent material remain local under NG-52.
- Do not claim phonetic equivalence or pronunciation correctness from Unicode normalization.

## Acceptance

- Regression tests for Bengali NFC canonical equivalence, whitespace handling, punctuation preservation, and distinct spelling mismatch.
- Existing transcript validator tests remain green.
- Python CI and the existing E2E workflow capped at 60 seconds; no 5-minute MP4 artifacts.
- No renderer, audio, transcript, or timeline mutation.
