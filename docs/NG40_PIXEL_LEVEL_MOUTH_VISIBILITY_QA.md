# NG-40 — Pixel-level mouth visibility QA

## Purpose

Advance NG-39 from rectangle-only visibility estimates by inspecting decoded pixels inside each projected mouth ROI. The analyzer estimates how much renderer-character artwork remains visible when foreground artwork, overlays or partial clipping cover the face.

## Behavior

- Segment likely character pixels using the configured skin color plus the renderer's burgundy/pink mouth palette.
- Normalize each sample's actor-pixel coverage against the strongest observed sample for that speaker in the scene.
- Combine pixel-derived visibility with NG-39's conservative geometric visibility estimate; exclude samples below the existing 35% threshold.
- Report pixel-visibility method, reference coverage, minimum/mean effective visibility and separate geometric visibility statistics.
- Preserve decoded mouth activity/audio RMS alignment and all existing scene/camera/head-motion projection.

## Validation

Regression tests cover fully visible and partially covered palette masks and recognition of the renderer mouth palette. Exact-head Python CI and 1-minute E2E rendering must pass before merge; 5-minute MP4 generation is disabled by the storage policy.

## Limitations

This is pixel-color segmentation, not semantic segmentation or per-object alpha ownership. Foreground artwork sharing the character's skin/mouth colors can be counted as actor pixels; custom palettes and lighting may reduce detection. Normalization assumes at least one relatively unobscured sample in each speaker/scene. RMS correlation is not phoneme recognition or perceptual lip-sync certification. Review voiced MP4s with sound.
