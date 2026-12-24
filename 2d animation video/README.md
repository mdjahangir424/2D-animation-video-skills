# 2D Animation Video Skill

Create stylized 2D story, cartoon and explainer MP4 videos.

Install Python 3.10+, Pillow and FFmpeg. From this directory run:

```bash
python Scripts/render.py Examples/demo.json output.mp4
```

For Bangla speech timing, run the root-level `speech_alignment.py` helper and see the [Bangla speech alignment guide](../SKILL.md). Phone durations use generic relative weights, and common Bengali IPA diacritics/affricates map to broader viseme classes. These are estimates, not acoustic forced alignment; review the timeline before production use.

Set the JSON `font` field to a local Bengali Unicode font such as Noto Sans Bengali. See [SKILL.md](SKILL.md) for scene options and limitations.
