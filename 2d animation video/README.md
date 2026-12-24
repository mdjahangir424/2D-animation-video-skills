# 2D Animation Video Skill

Create stylized 2D story, cartoon and explainer videos as MP4 from JSON scenes.

## Quick start
Install Python 3.10+, Pillow and FFmpeg. From this directory run:

```bash
python Scripts/render.py Examples/demo.json output.mp4
```

For Bangla text, set the JSON `font` field to a local Bengali Unicode font such as Noto Sans Bengali.

See [SKILL.md](SKILL.md) for the scene format, animation options, audio support, and limitations. This renderer makes stylized 2D animation; it does not generate photorealistic AI video, voices, music, or phoneme-accurate lip-sync.


Phoneme-timed lip-sync is supported through a per-character `phonemes` timeline. Provide scene-relative start/end times and phoneme labels; the renderer maps them to broad viseme mouth poses. Automatic Bengali pronunciation conversion and forced alignment are not yet included.
