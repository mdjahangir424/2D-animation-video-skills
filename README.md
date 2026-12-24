# 2D Animation Video Skill

Create stylized 2D story, cartoon and explainer videos as MP4 from JSON scene files.

## Quick start
1. Install Python 3.10+, Pillow and FFmpeg.
2. Set a Bengali font in the JSON `font` field when rendering Bangla.
3. Run:

```bash
python -m pip install -r requirements.txt
python render.py examples/advanced_demo.json output.mp4
```

## Features
- 16:9 and 9:16 video output
- Animated shapes, text, images and stylized characters
- Articulated character limbs, walking gait, waving and poses
- Facial expressions, blinking, timed mouth movement and audio-driven lip-sync
- Keyframe motion with easing and opacity
- Animated camera pan/zoom and fade-to-black scene transitions
- Text wrapping and optional narration/music audio muxing
- Bengali Unicode font support (font file supplied by user)

See [SKILL.md](SKILL.md) for the complete scene format and workflow.

Audio is optional. To add narration, include an `"audio": "narration.mp3"` field in the JSON and place that file at the referenced path. The default demo runs without an audio asset.

**Limit:** This is a 2D renderer, not a photorealistic AI video generator. Audio-driven lip-sync follows voice energy (works with Bengali and other languages) but does not recognize phonemes or visemes. Voice and music must be supplied as audio files.


Phoneme-timed lip-sync is supported through a per-character `phonemes` timeline. Provide scene-relative start/end times and phoneme labels; the renderer maps them to broad viseme mouth poses. Automatic Bengali pronunciation conversion and forced alignment are not yet included.
