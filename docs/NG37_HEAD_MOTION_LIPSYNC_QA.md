# NG-37 — Head-motion-aware Decoded Lip-Sync QA

## Purpose

Extend NG-36's camera-aware decoded mouth ROI projection to follow the renderer's time-varying head position. The analyzer now applies the same per-sample head bob, timed head nod, jump offset, profile body lean, and horizontal turn-compression state used by the procedural character renderer. It also mirrors the renderer's inferred travel-facing/profile state for animated horizontal movement.

## Validation

Synthetic regression coverage verifies timed head-nod displacement and profile lean/facing direction. Existing tests continue to cover decoded audio/video comparison, camera pan/zoom, and profile-side projection.

## Limitations

This remains a renderer-specific geometric ROI estimate. Foreground arm/prop/character occlusion and arbitrary custom artwork are not segmented; the palette detector may miss other art styles. Audio RMS correlation measures activity timing, not phoneme identity, pronunciation, or perceptual correctness. A real voiced MP4 still needs human audio/video review.
