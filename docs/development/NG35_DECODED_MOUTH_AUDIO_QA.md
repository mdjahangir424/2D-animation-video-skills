# NG-35 — Decoded Mouth Motion vs Audio QA

## Purpose

Measure actual decoded MP4 mouth-region pixels against decoded audio energy. This is a rendered-output check, not a check of intended viseme metadata alone.

## Run

Use the exact story JSON that produced the MP4:

\`\`\`bash
python qa/rendered_lipsync_qa.py output.mp4 story.json \\
  --sample-fps 12 --max-lag-seconds 0.25 \\
  --report artifacts/rendered-lipsync-qa.json
\`\`\`

The analyzer reads the MP4 with FFmpeg, computes per-window audio RMS, samples decoded frames, estimates each procedural character's mouth ROI from scene coordinates, and measures the burgundy/pink mouth-pixel ratio. It reports the best bounded cross-correlation, lag, sample count, and signal ranges per speaking character.

## Interpretation

- \`CORRELATION_OBSERVED\`: decoded mouth-pixel activity and audio RMS co-vary within the configured lag search.
- \`LOW_CORRELATION_REVIEW\`: the measured correlation is below the configured threshold; inspect the video and audio.
- \`INSUFFICIENT_VARIATION\`: one of the measured signals does not vary enough for a correlation result.
- The report may be \`PASS_WITH_LIMITATION\` when review warnings exist. A low correlation is a review warning, not a claim that the exact phonemes are wrong.

## Limitations

This first analyzer is tailored to the repository's stylized procedural renderer and its mouth palette. Mouth ROIs are estimated from scene geometry; camera motion, profile views, occlusion, unusual poses, zooms, and custom art/colors can reduce accuracy. Audio RMS is an activity envelope, not phoneme identity or forced alignment. Correlation is not proof of perceptually correct lip-sync. A representative voiced MP4 must still be watched and listened to by a human reviewer.

The tool does not modify the video, story, or render behavior.
