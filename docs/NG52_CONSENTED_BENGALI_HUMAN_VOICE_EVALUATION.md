# NG-52 — Consented Bengali human-voice evaluation protocol

## Goal

Establish a reproducible evaluation path for Bengali human recordings with documented permission and independently reviewed annotations. This milestone must distinguish actual human-recording evidence from generated TTS fixtures and from synthetic unit-test media.

## Privacy and provenance requirements

- Process source recordings locally by default.
- Do not commit, attach to pull requests, or upload raw recordings, transcripts containing personal identifiers, or consent documents to CI artifacts.
- Require an explicit permission basis and consent status, with evaluation use explicitly permitted.
- Require a verified Bengali transcript, recording metadata, a SHA-256 digest, and a reviewed word/phoneme reference.
- Keep dataset paths inside the selected dataset directory; reject path traversal and checksum mismatches.
- Do not call external speech services or upload recordings unless the user separately configures and authorizes that action.

## Evaluation stages

1. Validate the gold-set manifest with `alignment_goldset.py`.
2. Verify recording duration, sample rate, channels, audio integrity, and the manifest checksum locally.
3. Verify that the reviewed reference and the exact scene-relative phoneme/viseme timeline refer to the same transcript and speaker.
4. Compare timing intervals with the existing `alignment_benchmark.py` evaluator where a hypothesis timeline is available.
5. Run `rendered_lipsync_qa.py` against the rendered sample and exact scene JSON only after confirming that the rendered mouth timeline was authored from the reviewed timing reference.
6. Produce a combined JSON report that clearly separates provenance checks, annotation/timing evaluation, decoded signal diagnostics, exclusions, and human-review requirements.

## Critical interpretation rule

Replacing the audio track of an existing TTS-rendered video with a human recording is not sufficient evidence of human-voice lip-sync. The mouth animation must be generated from, or demonstrably synchronized to, the reviewed human-recording timeline. Otherwise, the result is only an audio-substitution diagnostic and must be labeled accordingly.

A passing manifest validates metadata, permissions, checksum and annotation structure; it does not prove that Bengali phonetic annotations are linguistically correct. Decoded audio RMS and mouth-pixel correlation are broad activity signals, not phoneme recognition or perceptual certification.

## CI and storage policy

- CI may use synthetic fixtures to test the evaluation code, but must label them synthetic and must not claim human-recording validation.
- Raw human recordings remain local and are excluded from CI artifacts.
- Automated E2E video rendering is limited to 60 seconds.
- Do not generate 5-minute MP4 artifacts unless explicitly requested.

## Acceptance criteria

- Tests cover missing consent, unsupported permission basis, unverified transcript, absent independent reviewer, invalid intervals, path traversal, missing audio, checksum mismatch, duration mismatch, and mismatched speaker/transcript/timeline.
- A valid local fixture produces a structured report with separate provenance and signal-evidence sections.
- Existing Python tests pass.
- The 1-minute E2E render and media QA pass on the exact PR head.
- The PR remains draft until reports and limitations are reviewed; no merge to `main` without explicit user approval.
