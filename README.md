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
- Character walking and timed mouth movement
- Keyframe motion with easing and opacity
- Text wrapping and external narration/music audio muxing
- Bengali Unicode font support (font file supplied by user)

See [SKILL.md](SKILL.md) for the complete scene format and workflow.

**Limit:** This is a 2D renderer, not a photorealistic AI video generator. Mouth movement is timed animation, not phoneme-accurate lip-sync. Voice and music must be supplied as audio files.
