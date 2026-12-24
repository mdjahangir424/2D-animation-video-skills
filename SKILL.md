---
name: 2d-animation-video
description: Create 2D cartoon and explainer MP4 videos from storyboards and JSON scenes. Use for animated stories, character movement, talking-character mockups, motion text, and social videos.
compatibility: Python 3.10+, Pillow, FFmpeg
---

# 2D Animation Video Skill

Generate an MP4 from a JSON storyboard using the included Pillow + FFmpeg renderer.

## Workflow
1. Confirm story/topic, target duration, aspect ratio (16:9 landscape or 9:16 vertical), language, and visual style.
2. Break the story into scenes of roughly 3-8 seconds.
3. Prepare local image assets, a font file, and optional narration/music audio.
4. Write a UTF-8 scene JSON file and render with `python render.py scene.json output.mp4`.
5. Inspect representative frames for Bangla shaping, text clipping, overlap, and pacing.

## Scene JSON
Top-level fields: `width`, `height`, `fps`, optional `font`, optional `audio`, and `scenes`.
- Landscape: 1280x720; vertical: 720x1280.
- FPS: 24 or 30 recommended; supported range 1-60.

Each scene has `duration`, optional `background`, `background_objects`, `camera`, and `transition`, plus an `objects` array. `background` accepts a flat colour or `{ "type": "gradient", "top": "#...", "bottom": "#..." }`; optional `glow` adds a soft atmospheric light. `background_objects` are rendered behind foreground objects for layered scenery.
Supported objects:
- `circle`: x, y, r, color
- `rect`: x, y, w, h, color
- `text`: x, y, text, size, color; optional max_width, anchor, align, spacing
- `person`: x, y (feet position), size; optional clothing, hair, walk, speaking, expression, arm_pose, blink settings, look, `lip_sync: true`, or a `phonemes` timeline. Character rendering adds facial highlights, cheek tint, nose and clothing-collar details.
- `image`: x, y, w, h, src

## Visual quality and depth\nUse gradient backgrounds and `background_objects` to build foreground/midground silhouettes, sun or moon shapes, ground planes, and environmental details. Keep background objects separate from characters so scene depth and visual hierarchy remain clear. See `examples/cinematic_demo.json`.\n\n## Motion and speech
Objects may use `to` with numeric end values and optional `start`, `end`, and `easing`. Characters support articulated limbs, walking gait, hand/foot details, expressions, blinking, waving and hands-on-hips poses.

A person can use `speaking: [[0.2, 1.4]]` for timed mouth movement. Set `lip_sync: true` and provide top-level narration audio to drive mouth opening from an audio-energy envelope. For phoneme-specific poses, supply scene-relative `phonemes` entries with `start`, `end`, and `phoneme` fields; the renderer maps these to broad viseme classes.

## Bangla speech alignment
Optional automatic transcription/timing is available with `speech_alignment.py`:
```bash
python -m pip install -r requirements-speech.txt
python speech_alignment.py narration.wav --model small --output speech_alignment.json
```
This requires FFmpeg and eSpeak NG installed separately, with the Bengali voice available. faster-whisper produces Bengali transcription and word timestamps. eSpeak NG/phonemizer converts each word to IPA phones; phone intervals are allocated with generic duration weights (rather than equal splits), and the viseme mapper normalizes common IPA diacritics and affricates.

**Accuracy limitation:** this is not acoustic forced alignment. Word boundaries are model-estimated, and phone boundaries are estimated from word durations and generic phone weights, not detected from the waveform. Bengali pronunciation depends on context, dialect, and colloquial speech. Review/correct the JSON before expecting close lip-sync. Do not describe this pipeline as phoneme-perfect or as a Bengali forced aligner.

## Bengali and dependencies
Set `font` to a local Bengali Unicode font such as Noto Sans Bengali. Pillow with libraqm is recommended for complex-script shaping. Core requirements are in `requirements.txt`; optional ASR/G2P dependencies are in `requirements-speech.txt`.


### Bengali viseme mouth geometry
The renderer uses separate stylized mouth profiles for bilabial closure (MBP), lip-to-teeth contact (FV), tongue-visible (L), sibilant teeth slit (SS), affricate (CH), wide front vowels (EE/E), rounded back vowels (O/U), and open vowel (AA). These are broad visual targets, not a one-mouth-shape-per-letter rule. Phoneme labels and scene-relative timing should be reviewed against the actual Bengali audio; interpolated phone timestamps are estimates, not forced alignment.
