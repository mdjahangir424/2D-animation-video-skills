# NG-39 — Text-overlay-aware decoded lip-sync QA

## Purpose

Extend NG-38 so decoded mouth-ROI visibility accounts for scene text, speech bubbles and the active subtitle bar. These overlays are composited above character artwork and can obscure the mouth even when no foreground character or prop overlaps it.

## Behavior

- Estimate text bounds using the renderer's font loading, wrapping, anchor, line spacing and stroke-width settings.
- Estimate active speech-bubble bounds from renderer text metrics, pop timing, rounded body and optional tail extent.
- Include the active caption bar using the renderer's caption placement and line-width calculations.
- Apply shot and camera transforms to scene title objects; keep captions in screen coordinates because the renderer draws them after camera compositing.
- Treat text and bubbles as overlays above actors regardless of their position in the scene object list.
- Add detected overlay labels to the existing occlusion report and filter/normalize mouth samples using the combined visibility mask.

## Validation

Regression tests cover text placed before a speaker in the scene list, active and inactive speech bubbles, and active caption-bar overlap. Exact-head Python and 1-minute/5-minute E2E CI must pass before merge.

## Limitations

Overlay bounds are conservative rectangles. Transparent glyph regions, exact rounded-bubble silhouettes and alpha-composited pixel coverage are not segmented. Audio RMS correlation remains a timing signal, not phoneme recognition or perceptual lip-sync certification. Review voiced MP4s with sound.
