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

The JSON contains Whisper word timestamps and a `phonemes` timeline. Copy that timeline to the speaking character's `phonemes` field in the scene JSON. Phone intervals are now duration-weighted (vowels generally receive more time than short stops), and common Bengali IPA diacritics/affricates map more reliably to visemes. These are still estimates based on Whisper word timestamps and generic phone weights, **not acoustic forced alignment**. Review timings; Bengali pronunciation is context-sensitive and this pipeline does not promise phoneme-perfect lip-sync.

See [SKILL.md](SKILL.md) for the complete scene format and workflow.
\n\n## Cinematic visuals\nThe renderer supports flat or vertical-gradient scene backgrounds, optional atmospheric glow, and `background_objects` for layered scenery behind the main action. Character drawings include refined facial highlights, cheek tint, nose and clothing-collar details. See `examples/cinematic_demo.json` for a vertical sample.\n

Bengali lip-sync now renders distinct mouth geometry profiles for closed bilabials, lip-to-teeth consonants, sibilants, affricates, wide vowels and rounded/open vowels. See `lip_sync.py` and `tests/test_bengali_viseme_geometry.py`. Timing still depends on the quality of the supplied phoneme alignment.
