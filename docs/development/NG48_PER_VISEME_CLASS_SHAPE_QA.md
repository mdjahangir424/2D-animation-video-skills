# NG-48 — Per-viseme class shape accuracy QA

NG-48 extends the aggregate NG-45 decoded mouth-shape comparison with a per-authored-viseme breakdown. Each class reports visible sample count, matched sample count, match rate, mean log-shape error and a status. A weak class is surfaced even when other classes produce a healthy aggregate result.

The analyzer uses the existing NG-45 renderer-specific mouth-palette bounding-box features and the authored phoneme-to-viseme mapping. It does not change story data, phoneme timing, viseme mapping, audio or animation.

Statuses:
- `NO_PHONEME_TIMELINE`: no authored phoneme timeline is available.
- `INSUFFICIENT_CLASS_SAMPLES`: no class has enough visible samples for a useful decision, or an individual class has too few samples.
- `VISEME_CLASS_PATTERN_OBSERVED`: adequately sampled classes meet the configured shape-match heuristic.
- `VISEME_CLASS_SHAPE_REVIEW`: at least one adequately sampled class has a low shape-match rate.

This is a renderer-specific geometry heuristic, not semantic mouth recognition, phoneme correctness or perceptual lip-sync certification. Palette, crop, compression, occlusion and sparse authored timelines can affect results. Human review with sound remains necessary.

Python regression tests remain enabled. End-to-end video rendering remains limited to one minute; no five-minute MP4 artifacts are generated.
