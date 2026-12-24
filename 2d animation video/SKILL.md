---
name: 2d-animation-video
description: Make 2D animation videos (MP4) from a story, script or idea - explainers, cartoon scenes, motion text, social shorts. Use whenever the user asks for a 2D animation, cartoon video, animated explainer or "animation banao", even if they do not mention MP4.
compatibility: Python 3, Pillow, ffmpeg
---

# 2D Animation Video

Turn an idea into an MP4 by writing a scene file (JSON) and rendering it with `scripts/render.py`.

## Workflow
1. Settle subject, length, shape (16:9 `1280x720`, or 9:16 `720x1280`) and on-screen language. Ask only if the subject is missing.
2. Write a short storyboard: one line per scene (what is seen, what moves, seconds). 3-5 seconds per scene reads well.
3. Write `scene.json` (format below, sample in `examples/demo.json`).
4. Render: `python scripts/render.py scene.json out.mp4`
5. Look at a few frames before delivering, to catch text running off screen or shapes overlapping:
   `ffmpeg -ss 2 -i out.mp4 -frames:v 1 check.png`

## Scene format
Top level: `width`, `height`, `fps`, `font` (optional .ttf path), `scenes`.
Scene: `duration` (seconds), `background` (hex color), `objects` (drawn in order).

| type | fields |
|---|---|
| circle | x, y, r, color |
| rect | x, y, w, h, color (x, y = center) |
| text | x, y, text, size, color (centered) |
| person | x, y (feet), size, color, walk (true swings the limbs) |
| image | x, y, w, h, src (PNG with transparency) |

Any object may have `to` (end values for x, y, r, w, h, size), and `start`/`end`
(seconds within the scene) to time the motion. Motion eases in and out.

## Limits
- No voice or music is generated. If the user supplies audio, add it with
  `ffmpeg -i out.mp4 -i audio.mp3 -c:v copy -shortest final.mp4`.
- Bangla script needs a Bangla font in `font` and Pillow built with raqm,
  otherwise conjuncts break. Check one frame.
