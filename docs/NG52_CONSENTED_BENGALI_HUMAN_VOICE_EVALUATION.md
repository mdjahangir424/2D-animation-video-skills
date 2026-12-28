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


## Local evaluation runner

Use the local runner only with a manifest that adds a `scene_binding` object containing `character_name`, `speaker_id`, `timeline_source=reviewed_human_reference`, and the SHA-256 of the verified Bengali transcript in `transcript_sha256`. The scene must reference the same local recording in its top-level `audio` field, and exactly one matching character must carry a phoneme timeline identical to the reviewed reference.

Run:

```bash
python human_voice_evaluation.py path/to/manifest.json --scene path/to/scene.json -o evaluation.json
```

Optional `--hypothesis alignment.json` adds the existing word/phoneme timing benchmark. Optional `--video sample.mp4` runs decoded mouth/audio QA against the exact scene JSON, only after the human-audio and timeline binding checks pass. The report is local; do not commit personal recordings, manifests containing identifying information, or evaluation outputs. CI tests use synthetic WAV fixtures only.
