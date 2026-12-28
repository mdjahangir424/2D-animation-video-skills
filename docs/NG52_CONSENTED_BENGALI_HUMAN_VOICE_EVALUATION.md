# NG-52 — Consented Bengali human-voice evaluation protocol

## Goal

Establish a local-first evaluation path for Bengali human recordings with documented permission and independently reviewed annotations. Synthetic CI fixtures must never be presented as human-recording validation.

## Privacy and provenance

- Process recordings locally by default.
- Never commit or upload raw recordings, personal identifiers, or consent documents to CI artifacts.
- Require documented permission, explicit consent, permitted evaluation use, verified Bengali transcript, recording metadata, SHA-256, and independently reviewed word/phoneme annotations.
- Keep recording paths inside the selected dataset directory and reject traversal/checksum mismatches.
- Do not call external speech services or upload recordings unless separately configured and authorized.

## What the current renderer can validate

The current dialogue compiler emits a top-level audio track and per-character `speaking` intervals. It does not emit a per-phoneme mouth-shape timeline in the compiled scene JSON. The NG-52 runner therefore checks that the reviewed reference phoneme intervals are covered by the matching character's authored speaking intervals, using scene offsets across scenes. This is **coarse speaker/dialogue timing coverage**, not phoneme-level mouth-shape synchronization.

The runner also checks that the scene audio path resolves to the same consented local recording, verifies audio metadata/checksum, and binds the scene to the verified transcript hash and speaker identity.
 When `--video` is supplied, it additionally decodes the MP4 audio and checks signal identity against the consented recording (allowing a bounded codec/render offset and gain changes). This catches a TTS or unrelated audio track substituted into the rendered video; it is a signal-identity check, not a speech-content or lip-sync certification.

## Evaluation stages

1. Validate the gold-set manifest with `alignment_goldset.py`.
2. Verify recording duration, sample rate, channels, audio integrity, and SHA-256 locally.
3. Verify scene audio identity and that reviewed phoneme intervals fall within the matching speaker's scene-relative speaking intervals.
4. Optionally compare an alignment hypothesis with `alignment_benchmark.py`.
5. Optionally run `rendered_lipsync_qa.py` against the rendered sample and exact scene JSON after provenance and coarse timing checks pass.
   Before that QA, decode the MP4 audio and compare it with the consented source recording using bounded-offset Pearson correlation; reject missing, silent, too-short, truncated, duration-mismatched, or substituted audio (minimum correlation 0.90). Duration difference is limited to 80 ms for short clips or 0.5% of source duration for longer recordings, accommodating small AAC/container padding without accepting material truncation.
6. Produce a JSON report separating provenance, scene binding, optional alignment, decoded signal diagnostics, errors, and limitations.

## Critical interpretation rule

Replacing the audio track of an existing TTS-rendered video with a human recording is not sufficient evidence of human-voice lip-sync. The scene must reference the consented recording, and the reviewed timing must be represented by the matching character's authored speaking intervals. Even then, the current scene format only validates coarse dialogue timing. It does not establish that mouth shapes match individual phonemes.

A passing manifest validates documented provenance, checksum, and annotation structure; it does not prove that Bengali phonetic annotations are linguistically correct. Decoded audio RMS and mouth-pixel correlation are broad activity signals, not phoneme recognition or perceptual certification.

## Local runner

Add a `scene_binding` object with `character_name`, `speaker_id`, `timeline_source=reviewed_human_reference`, and the SHA-256 of the verified Bengali transcript in `transcript_sha256`. The scene's top-level `audio` must resolve to the same recording file.

```bash
python human_voice_evaluation.py path/to/manifest.json --scene path/to/scene.json -o evaluation.json
```

Optional `--hypothesis alignment.json` adds the word/phoneme timing benchmark. Optional `--video sample.mp4` runs decoded mouth/audio QA against the exact scene JSON, only after source-audio and speaking-interval checks pass. Reports stay local; do not commit personal recordings, identifying manifests, or evaluation outputs.

## CI and storage policy

- CI uses synthetic WAV fixtures only and makes no human-recording validation claim.
- Raw human recordings and consent documents remain local.
- Automated E2E video rendering is limited to 60 seconds.
- Do not generate 5-minute MP4 artifacts unless explicitly requested.

## Acceptance criteria

- Tests cover missing consent, audio substitution, transcript-hash mismatch, reviewed intervals outside speaking intervals, and valid local fixture processing.
- Existing Python tests pass.
- The 1-minute E2E render and media QA pass on the exact PR head.
- The PR remains draft until code and limitations are reviewed; no merge to `main` without explicit user approval.
