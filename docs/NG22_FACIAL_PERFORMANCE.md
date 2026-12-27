# NG-22 — Advanced Facial Performance Controls

NG-22 adds deterministic facial performance channels to the existing 2D character renderer.

## Channels

- `eye_open`: normalized eye aperture, from 0.25 to 1.6.
- `brow_raise`: eyebrow lift, from -0.5 to 0.5.
- `squint`: eyelid narrowing, from 0.0 to 1.0.

The renderer derives conservative defaults from the existing expression labels (smile, happy, neutral, sad, angry, surprised). Explicit per-character values and action values override those defaults. Action changes use the existing `blend` duration and smoothstep interpolation.

Example character action:

```json
{
  "at": 2.0,
  "expression": "surprised",
  "eye_open": 1.45,
  "brow_raise": 0.45,
  "squint": 0.0,
  "blend": 0.35
}
```

The same controls are applied to front and profile face drawing. Scene validation rejects non-finite and out-of-range values before rendering.

## Scope and limitations

- This is deterministic procedural animation, not a trained facial-motion model.
- It does not infer facial movement from a camera, audio waveform, or motion capture.
- Mouth shape and Bengali phoneme alignment remain governed by the existing lip-sync pipeline.
- Expression labels still select the existing mouth shapes; NG-22 smoothly blends the added eye/brow/squint channels.
- Character identity and clothing are unchanged; no default scene styling or color changes.

## Validation

Unit tests cover expression presets, interpolation, explicit overrides, schema bounds, and pixel-level render changes for all three controls. End-to-end 1-minute and 5-minute story render checks are run by the repository CI.
