# NG-14 — Multi-track timeline editor

The Studio now derives a synchronized six-track timeline from the compiled project:

- **Video:** scene spans on the project time axis.
- **Character:** character presence spans for each scene.
- **Dialogue:** caption/dialogue clips with speaker labels.
- **Voice:** the compiled narration/dialogue audio file, when present.
- **Music:** the external music file, when present.
- **SFX:** scene sound events, including ambient duration and one-shot defaults.

All displayed positions are absolute project seconds. Caption and SFX timestamps are stored relative to their owning scene, so the editor converts absolute timeline positions safely when applying edits.

In **মাল্টি-ট্র্যাক টাইমলাইন**, choose **ক্লিপ Move / Trim করুন** to move or trim a dialogue or SFX clip. Edits must remain inside the original scene and have a positive duration. The editor updates a copy of the project configuration and preserves the rest of the scene data.

Video, character, voice and music spans are currently read-only. This increment does not yet provide drag-and-drop waveform editing, keyframes, track gain/panning, transitions editing, or arbitrary cross-scene clip movement. Voice/music are represented as full-project clips because the current renderer config exposes them as project-level media references.
