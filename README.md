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
- Articulated character limbs, walking gait, facial expressions and blinking
- Keyframe motion with easing, opacity, camera pan/zoom and scene transitions
- Audio-energy and phoneme-timed lip-sync
- Optional Bangla speech transcription and estimated phoneme timeline generation

## Bangla speech-to-lip-sync workflow
Install the optional dependencies in `requirements-speech.txt`, FFmpeg, and eSpeak NG with its Bengali voice. Then run:

```bash
python -m pip install -r requirements-speech.txt
python speech_alignment.py narration.wav --model small --output speech_alignment.json
```

The JSON contains Whisper word timestamps and a `phonemes` timeline. Copy that timeline to the speaking character's `phonemes` field in the scene JSON. These phone boundaries are interpolated within Whisper word timestamps using eSpeak NG Bengali G2P; they are estimates, **not acoustic forced alignment**. Review the timings for high-precision work. Bengali orthography and pronunciation are context-sensitive, so this pipeline does not promise phoneme-perfect lip-sync.

See [SKILL.md](SKILL.md) for the complete scene format and workflow.
