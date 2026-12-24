---
name: 2d-animation-video
description: Create 2D cartoon and explainer MP4 videos from storyboards and JSON scenes. Use for animated stories, character movement, talking-character mockups, motion text, and social videos.
compatibility: Python 3.10+, Pillow, FFmpeg
---

# 2D Animation Video Skill

Generate an MP4 from a JSON storyboard using the included Pillow + FFmpeg renderer.

## Workflow
1. Confirm the story/topic, target duration, aspect ratio (16:9 landscape or 9:16 vertical), language, and visual style. Ask only for missing essentials.
2. Break the story into scenes of roughly 3-8 seconds. Keep each scene visually simple and specify the action.
3. Prepare local image assets (transparent PNG recommended), a font file, and optional narration/music audio.
4. Write a UTF-8 scene JSON file. Use relative asset paths so the project is portable.
5. Render with `python render.py scene.json output.mp4`.
6. Extract and inspect representative frames with FFmpeg before delivery. Check Bangla conjuncts, text clipping, character overlap, and scene pacing.

## Scene JSON
Top level fields: `width`, `height`, `fps`, optional `font`, optional `audio`, and `scenes`.
- Landscape: 1280x720 (16:9)
- Vertical: 720x1280 (9:16)
- FPS: 24 or 30 recommended; renderer accepts 1-60.

Each scene has `duration` in seconds, optional `background`, and an `objects` array.
Supported objects:
- `circle`: x, y, r, color
- `rect`: x, y, w, h, color
- `text`: x, y, text, size, color; optional max_width, anchor, align, spacing
- `person`: x, y (feet position), size; optional skin, shirt, pants, shoes, hair, outline, walk, speaking, walk_speed, arm_pose (`swing`, `wave`, `hands_on_hips`), wave_side, expression (`smile`, `sad`, `surprised`), blink_period, blink_offset, and look; optional `lip_sync: true` for audio-driven mouth opening
- `image`: x, y, w, h, src (PNG/JPEG image path)

### Camera and scene transitions
A scene may define `camera` with `from` and `to` states, each containing optional `x`, `y`, and `zoom` values. `x`/`y` are pixel offsets from the frame center; `zoom` ranges from 0.1 to 4. Optional `start`, `end`, and `easing` control the camera move. Example: `camera: {from: {zoom: 1}, to: {x: 80, y: -20, zoom: 1.2}}`.

Set `transition: {type: "fade", duration: 0.5}` for a fade through black at the scene boundaries, or `transition: "cut"` for an immediate cut. Fade duration is in seconds.

### Motion
Any object can use `to` with numeric end values for x, y, r, w, h, or size. Optional `start` and `end` set motion timing within the scene. Easing options: smooth (default), linear, ease_in, ease_out. `opacity` supports simple fades when animated with `to`.

### Character speech
A person supports articulated two-segment arms and legs, hand/foot details, a ground shadow, timed blinking, expressions, waving, hands-on-hips, and walking gait. Include `speaking: [[0.2, 1.4], [2.0, 2.8]]` to animate mouth movement during those scene-relative intervals. This remains stylized 2D animation, not phoneme-accurate lip-sync. Add narration through the top-level `audio` field; the audio file is muxed into the final MP4. Set `lip_sync: true` on a person to drive mouth opening from the narration's audio-energy envelope. This is language-independent amplitude synchronization, not phoneme/viseme recognition. Requires top-level `audio`. For phoneme-timed mouth poses, add a scene-relative `phonemes` array to the person, e.g. `[{"start":0.00,"end":0.12,"phoneme":"m"},{"start":0.12,"end":0.28,"phoneme":"a"}]`. The renderer maps phoneme labels to broad viseme classes (MBP, FV, L, SS, CH, EE, E, O, U, AA, REST). Supply timings from a trusted forced aligner or reviewed annotation. Bengali letters are not one-to-one with phonemes; this feature does not yet perform automatic Bengali grapheme-to-phoneme conversion or forced alignment.

## Bangla and audio
Set `font` to a local Bengali Unicode font such as Noto Sans Bengali. Pillow should be built with libraqm for best complex-script shaping. Always inspect a rendered frame for যুক্তাক্ষর and line wrapping. Supply narration/music as a local audio file (MP3, WAV, or AAC supported by FFmpeg).

## Dependencies and limitations
Install Pillow and FFmpeg. The renderer creates stylized 2D characters from primitive shapes; it does not generate photorealistic humans, AI voices, original music, or realistic facial acting. For natural speech, record or generate narration separately and provide the audio file. Timed `speaking` mouth flaps remain available. For automatic audio-driven mouth opening, set `lip_sync: true` on a person and provide top-level `audio`; this follows audio energy and is not phoneme-accurate.
