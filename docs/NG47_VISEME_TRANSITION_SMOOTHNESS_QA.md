# NG-47 — Viseme transition smoothness QA

NG-47 compares decoded mouth bounding-box width and height across adjacent authored viseme changes. It excludes low-visibility samples and pairs separated by large timestamp gaps.

Per-character report fields include candidate and evaluated transitions, low-visibility and timestamp-gap exclusions, missing shape count, changed-transition count/rate, mean width/height deltas and a status.

This is a renderer-specific heuristic, not a perceptual smoothness metric or phoneme correctness certification. Palette, crop, compression, frame rate and authored timeline density affect results. Human review with sound remains necessary.

Regression tests cover geometry changes, visibility and gap exclusions, missing timeline/shape, invalid inputs and analyzer report integration. E2E rendering remains limited to 1 minute.
