---
name: 2d-animation-video
description: Create 2D cartoon and explainer MP4 videos from storyboards and JSON scenes. Use for animated stories, character movement, talking-character mockups, motion text, and social videos.
compatibility: Python 3.10+, Pillow, FFmpeg
---

# 2D Animation Video Skill

Generate an MP4 from a JSON storyboard using the included Pillow + FFmpeg renderer.

## Workflow
1. Confirm story/topic, target duration, aspect ratio (16:9 landscape or 9:16 vertical), language, and visual style. Ask only for missing essentials.
2. Break the story into scenes of roughly 3-8 seconds.
3. Prepare local image assets (transparent PNG recommended), a Bengali font file, and optional narration/music audio.
4. Write a UTF-8 scene JSON file. Use relative asset paths.
5. From this skill directory, render with `python Scripts/render.py scene.json output.mp4`.
6. Inspect representative frames for Bangla shaping, text clipping, overlap, and pacing.

## Scene JSON
Top-level fields: `width`, `height`, `fps`, optional `font`, optional `audio`, and `scenes`.
- Landscape: 1280x720; vertical: 720x1280.
- FPS: 24 or 30 recommended; supported range 1-60.

Each scene has `duration`, optional `background`, optional `camera` and `transition`, and an `objects` array.
Supported objects:
- `circle`: x, y, r, color
- `rect`: x, y, w, h, color
- `text`: x, y, text, size, color; optional max_width, anchor, align, spacing
- `person`: x, y (feet position), size; optional skin, shirt, pants, shoes, hair, outline, walk, speaking, walk_speed, arm_pose (`swing`, `wave`, `hands_on_hips`), wave_side, expression (`smile`, `sad`, `surprised`), blink_period, blink_offset, look, and optional `lip_sync: true`
- `image`: x, y, w, h, src

## Motion and speech
Objects may use `to` with numeric end values and optional `start`, `end`, and `easing` (`smooth`, `linear`, `ease_in`, `ease_out`). Opacity is supported.
Characters now support articulated limbs, walking gait, hand/foot details, ground shadows, timed blinking, expressions, waving and hands-on-hips poses. A person can use `speaking: [[0.2, 1.4]]` for timed mouth movement. This is not phoneme-accurate lip-sync. Add narration using the top-level `audio` field; FFmpeg muxes it into the MP4. Set `lip_sync: true` on a person to drive mouth opening from a language-independent audio-energy envelope. It is not phoneme/viseme recognition and requires top-level audio.

## Bangla and limitations
Set `font` to a local Bengali Unicode font such as Noto Sans Bengali. Pillow with libraqm is recommended for complex-script shaping; inspect a rendered frame.
This renderer creates stylized 2D characters. It does not generate photorealistic humans, AI voices, music, or phoneme-accurate audio-to-viseme lip-sync. Audio-energy lip-sync is supported when a person sets `lip_sync: true` and top-level narration is supplied. Supply narration/music as a local audio file.


## Phoneme-timed lip-sync

For more precise mouth poses, add a `phonemes` array to a `person`. Each entry uses scene-relative `start`, `end`, and `phoneme` fields. Example: `[{"start":0.00,"end":0.12,"phoneme":"m"},{"start":0.12,"end":0.28,"phoneme":"a"}]`. The renderer maps phonemes to broad viseme classes. Timings must come from a trusted forced aligner or reviewed annotation. Bengali graphemes do not map one-to-one to phonemes; automatic Bengali G2P and forced alignment are future work.
