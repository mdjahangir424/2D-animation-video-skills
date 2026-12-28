# NG-20 — Professional Audio Intelligence

NG-20 adds opt-in, deterministic signal-processing helpers and explainable mix guidance.

## Capabilities
- Dialogue clarity: conservative high-pass filtering, low-mid reduction, presence EQ and compression.
- Noise reduction: optional FFmpeg `afftdn` spectral denoising. It can create artifacts and should be auditioned; it is not source separation.
- Scene-aware music: per-scene `music_intensity` (0–2) with a short linear ramp at scene boundaries.
- Balance analysis and mastering recommendations based on project configuration, not an ML model or measured audio.
- Automatic transition smoothing for scene music intensity; existing timeline fades remain available for track starts/ends.

## Scene example
```json
{"duration": 6, "music_intensity": 0.35}
```

## Limitations
The analysis engine is explicitly labelled `deterministic_signal_heuristics`; it does not understand speech semantics, estimate masking perceptually, or train/adapt to a speaker. Noise reduction is broad spectral denoising and can damage ambience or music. Recommendations are configuration-only. Run NG-19 post-render audio QA and listen to the final render on headphones and phone speakers.

All NG-20 processing is disabled by default to preserve audio in existing projects. Enable it per project in the Audio Intelligence editor section.
