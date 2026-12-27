# NG-15 — Interactive timeline controls

The Studio now renders compact visual lanes for the synchronized Video, Character, Dialogue, Voice, Music and SFX tracks. Clip blocks are positioned against the same cumulative project-time scale. The current Streamlit interaction remains form/button based; it is not a pointer-driven drag-and-drop canvas.

## Clip operations

Dialogue and SFX clips support:
- Move / trim by entering absolute project start and end times.
- Split at a point strictly inside the selected clip. Caption text and SFX metadata are preserved on both resulting pieces.
- Duplicate immediately after the selected clip, provided the copy fits inside the original scene.
- Delete the selected clip.

All edits are applied to a deep copy of the project config. Scene-owned clips remain constrained to their original scene; Video and Character tracks are read-only.

## Audio controls and waveform preview

Voice and Music tracks have independent linear gain controls from 0.0 to 2.0 (1.0 = unity gain). The Voice gain is applied by FFmpeg during the audio mix; the Music gain continues to use the existing music mix path. When FFmpeg can decode the source file, the editor shows a compact RMS waveform preview. Waveform display is a visual summary, not an editable waveform or spectral analysis.

SFX events retain their per-event volume metadata. Track panning, keyframes, cross-scene clip movement, and pointer-driven drag-and-drop are not included in this increment.

## Validation

Run:
```bash
pytest -q tests/test_timeline_editor.py
```

The tests cover split, duplicate, delete, scene-boundary validation, volume validation, and the existing move/trim behavior.
