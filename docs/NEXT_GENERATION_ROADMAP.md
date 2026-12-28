# Next-Generation Animation Engine Roadmap

## Operating rules

- Develop each roadmap increment on a dedicated feature branch created from the latest `main`.
- Keep `main` protected; never merge or push roadmap changes to it without the user's explicit approval.
- Preserve existing script syntax, JSON scene format, Bengali font support, Windows packaging, and current rendering behavior unless a tested additive change is explicitly approved.
- Every milestone must include unit tests, regression tests, a rendered sample, and a review of the actual output. Passing CI alone is not a visual-quality sign-off.
- Storage policy: keep Python tests enabled and limit automated E2E video rendering to 1 minute. Do not generate 5-minute MP4 artifacts unless the user explicitly requests them.
- Keep optional network services optional. Offline/local rendering must remain possible.

## Baseline observed before development

The existing engine already has a Pillow/FFmpeg renderer, dialogue-script compiler, six character presets, gesture and expression timelines, story-driven camera shots, recurring-character stage continuity, Bengali voice generation, estimated phoneme timelines, scene ambience, media decode QA, and a 1-minute E2E render workflow. Older 5-minute workflow references below are historical; 5-minute MP4 artifacts are not part of current validation. Current phoneme timing is estimated rather than forced alignment. The local Streamlit MVP is template-driven and does not semantically understand arbitrary stories or generate custom artwork.

## Milestones

### NG-51 — Real Bengali voice-to-decoded-mouth validation (merged to main; PR #107)
- Extend the Bengali voice-sample workflow to analyze the rendered MP4's decoded audio and decoded character-mouth pixels using the exact compiled scene JSON.
- Keep speaker/timeline structural QA and media decode QA, then add decoded mouth/audio correlation and the existing visibility, speech-activity, turn-taking and viseme diagnostics to the same review artifact set.
- Enforce a hard 60-second maximum on the generated voice sample before decoded lip-sync analysis; retain Python tests and do not generate 5-minute MP4 artifacts.
- Upload the compiled scene, audio/video sample, structural QA and decoded lip-sync QA reports together for human review with sound.
- Validation: Python CI #941, 1-minute E2E #674 and Bangla voice sample #28 passed on exact PR head `55764d5e5208e72d14961e141d27889e8cff7c0a`; squash-merged as PR #107 (merge commit `eb4f88bd20137f612236c88e37fe58fde0b2dc92`).
- Limitations: CI TTS audio is generated speech, not a consented human-recording gold set; decoded mouth/audio correlation measures activity timing, not phoneme identity, pronunciation accuracy or perceptual synchronization. Human audio/video review remains required.
- No QA step modifies authored dialogue, voice audio, phoneme timing or animation.

### NG-52 — Consented Bengali human-voice evaluation protocol (feature branch; validation pending)
- Define a local-only evaluation path for genuinely licensed/consented Bengali human recordings; never upload raw voice recordings or personal identifiers to CI artifacts.
- Require the existing gold-set manifest checks: explicit recording consent, permitted evaluation use, documented rights, verified Bengali transcript, audio checksum, and independently reviewed word/phoneme annotations.
- Define how a human recording is paired with a rendered sample and how the exact scene-relative phoneme timeline is checked against the reviewed reference before decoded mouth/audio diagnostics are interpreted.
- Report provenance validation, recording/media properties, transcript and annotation coverage, timing differences, decoded mouth/audio diagnostics, exclusions and limitations in one machine-readable review report.
- Keep all audio processing local by default; do not transmit recordings to third-party services unless the user separately configures and authorizes that workflow.
- Add synthetic fixtures only for automated tests; synthetic or generated speech must never be labeled as a human-recording validation result.
- Keep automated E2E rendering at 1 minute maximum and create no 5-minute MP4 artifacts.
- Acceptance: tests for missing/invalid consent, path traversal, checksum mismatch, missing annotations, timing mismatch, media-duration mismatch, and successful local fixture processing; Python CI and 1-minute E2E must pass on the exact PR head.
- Limitations: a valid consent manifest establishes documented provenance and review metadata, not annotation correctness; decoded RMS/mouth-pixel analysis remains renderer-specific activity evidence, not phoneme recognition or perceptual lip-sync certification. Real recordings require human audio/video review.

