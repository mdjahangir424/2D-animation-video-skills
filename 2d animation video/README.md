# 2D Animation Video Skill

Create stylized 2D story, cartoon and explainer MP4 videos.

Install Python 3.10+, Pillow and FFmpeg. From this directory run:

```bash
python Scripts/render.py Examples/demo.json output.mp4
```

For Bangla speech timing, see the root [Bangla speech alignment guide](../SKILL.md) and run `speech_alignment.py` from the repository root. The optional pipeline uses Whisper word timestamps and estimated eSpeak NG Bengali phone timing. It is not acoustic forced alignment; review its output before production use.

Set the JSON `font` field to a local Bengali Unicode font such as Noto Sans Bengali. See [SKILL.md](SKILL.md) for scene options and limitations.
