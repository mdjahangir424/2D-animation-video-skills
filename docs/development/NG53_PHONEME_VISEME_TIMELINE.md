# NG-53 — Per-phoneme viseme timeline contract and provenance QA

## Problem

The renderer already accepts scene-relative `{start, end, phoneme}` entries and maps each active phone to a renderer viseme. The speech pipeline can currently create duration-weighted phone estimates inside Whisper word intervals. Those estimates are useful for animation previews but are not acoustic phone boundaries. Existing QA checks interval validity and speaker coverage, but the timeline does not consistently carry a stable link to its source word or an explicit statement of how its timing was obtained.

## Scope

1. Preserve legacy phone entries and their current rendering behavior.
2. Define additive metadata for stable `phone_id`, `word_id`, `speaker_id`, and `timing_source`.
3. Extend speaker-aware QA to validate non-empty word linkage when a phone ID is supplied, provenance labels, ownership, chronological order, overlap and speaking-interval coverage.
4. Keep the renderer read-only with respect to authored timing. Invalid or ambiguous metadata must be reported, not silently repaired.
5. Keep CI fixtures synthetic. Consented human recordings and consent documents stay local under the NG-52 safeguards.

## Timing provenance

- `estimated`: interpolated from word intervals and phoneme duration weights; never described as forced alignment.
- `reviewed`: boundaries manually checked against the recording by a qualified reviewer.
- `forced_alignment`: produced by a named external aligner, with model/version and configuration recorded. This label alone does not imply accuracy; benchmark evidence is required.

Optional confidence is a bounded numeric score only when the producing tool defines its meaning. Missing confidence is preferable to inventing a score.

## Non-goals

- No new bundled model weights or network requirement.
- No automatic correction of authored phone boundaries.
- No change to the existing viseme map, character geometry, camera, palette or visual design.
- No claim of phoneme recognition or perceptual lip-sync certification.
- No 5-minute render or MP4 artifact.

## Validation plan

- Legacy scene fixtures render and pass QA unchanged.
- Enriched timelines validate stable identifiers, non-empty word linkage and speaker ownership.
- Negative tests cover duplicate/empty phone IDs, missing word IDs, speaker mismatch, out-of-order or overlapping intervals, invalid phone bounds and malformed provenance labels.
- Cross-referencing word IDs against a canonical transcript word inventory, confidence-score semantics and media-duration bounds are not yet implemented; these require an explicit scene schema and are follow-up scope.
- Run Python CI and the existing E2E workflow, whose generated video is capped at 60 seconds.
- Review the JSON QA report and a short rendered sample; human A/V inspection remains required for quality sign-off.

## Acceptance boundary

NG-53 can prove that each authored phone is traceable to a word and speaker, that its timing metadata is internally consistent, and that the renderer consumes the intended viseme intervals. It cannot prove that an estimated boundary matches the actual acoustic phone. That requires independently reviewed Bengali recordings and a measured alignment benchmark.
