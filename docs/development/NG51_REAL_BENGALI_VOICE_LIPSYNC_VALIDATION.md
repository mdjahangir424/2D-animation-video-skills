# NG-51 — Real Bengali voice-to-decoded-mouth validation

## Purpose

Exercise the existing decoded lip-sync analyzer against the actual MP4 produced by the Bengali voice-sample workflow. The analyzer receives the exact compiled scene JSON that was rendered, then compares decoded audio RMS with decoded character-mouth pixel activity and reports its existing visibility, speech-activity, turn-taking and viseme diagnostics.

## Workflow

1. Compile the Bengali sample story with voice generation enabled.
2. Run speaker-to-mouth structural QA on the compiled scene JSON.
3. Render the voiced MP4 and require valid audio/video streams.
4. Reject the sample if its duration is zero or exceeds 60 seconds.
5. Run `rendered_lipsync_qa.py` at 12 samples per second and retain its JSON report.
6. Upload the scene JSON, MP4, structural report and decoded report together as a short-lived CI artifact for review.

The workflow is triggered by changes to the voice generation, lip-sync QA, decoded analyzer, relevant tests or its own definition. It can also be run manually.

## Interpretation

A report of `PASS` or `PASS_WITH_LIMITATION` means the analyzer completed without a fatal input/decoding error. Per-character statuses and warnings must still be reviewed. In particular, low correlation, insufficient variation, low visibility or missing samples are review signals, not successful synchronization evidence.

## Limitations

The CI sample uses generated Bengali TTS, not a consented human-recording gold set. Audio RMS correlation measures broad activity timing; it does not identify phonemes, validate pronunciation, perform acoustic forced alignment or certify perceptual lip-sync. Renderer-specific mouth-palette and ROI assumptions remain in force. Human review of the MP4 with sound is still required.

No QA step modifies the scene, dialogue, audio, phoneme timeline or animation. The workflow enforces a 60-second maximum and creates no 5-minute MP4 artifacts.

## Validation

- Existing Python unit/regression suite.
- Bengali voice-sample workflow on the exact pull-request head.
- Confirm the generated voice sample is at most 60 seconds and includes audio/video streams.
- Inspect the uploaded MP4 with sound and review both JSON reports before accepting visual-quality claims.
