# NG-38 — Occlusion-aware decoded lip-sync QA

## Purpose

Extend NG-37's head-motion-aware mouth ROI analysis with a conservative estimate of how much of each speaker's mouth ROI remains visible after later-drawn foreground objects are composited. The estimate respects scene object order and projects bounds through scene pan, shot framing and camera motion.

## Behavior

- Later-drawn people, animals, props, primitive shapes and image objects contribute conservative foreground bounds.
- Objects behind the speaking character do not count as occluders.
- Samples with less than 35% estimated visibility are excluded from the mouth/audio correlation.
- Partially visible samples have mouth activity normalized by the estimated visible fraction.
- Per-character reports include minimum/mean visibility, estimated visibility sample count, excluded sample count, and detected occluder labels.
- Text and speech-bubble overlays are reported as unmodelled rather than silently treated as visible.

## Validation

Regression tests cover foreground character overlap, behind-speaker ordering, non-overlapping objects, unmodelled text overlays, and visibility report fields. Exact-head Python and 1-minute/5-minute E2E CI must pass before merge.

## Limitations

This is a conservative geometric estimate, not pixel-level silhouette segmentation. Character, animal and prop bounds can overestimate occlusion; transparent image assets are treated as opaque rectangles. Text and speech bubbles are not geometrically masked. Audio RMS correlation still does not identify phonemes or prove perceptual lip-sync. Review representative voiced MP4s with sound.
