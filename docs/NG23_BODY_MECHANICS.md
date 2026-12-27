# NG-23 — Advanced Body Mechanics & Natural Character Motion

NG-23 adds deterministic body-mechanics controls to the existing character rig.

## Controls

- `body_lean`: torso lean from -0.2 to 0.2 character units.
- `body_balance`: gait counterbalance from -1.0 to 1.0.
- `stride_scale`: stride amplitude multiplier from 0.5 to 1.5.

Controls may be placed on a character or timed action. Action values blend over the existing `blend` duration. Walking and running receive subtle deterministic defaults for lean and opposite arm/leg counterbalance. Stride scaling is used by front and profile render rigs and by articulated limb diagnostics.

Example:

```json
{
  "walk": true,
  "gait": "run",
  "actions": [
    {"at": 1.0, "body_lean": 0.08, "body_balance": -0.35,
     "stride_scale": 1.2, "blend": 0.3}
  ]
}
```

## QA helper

`sample_motion_continuity(obj, times)` samples the body channels at requested times and reports sharp lean changes for review. It is a deterministic numerical diagnostic, not a physical biomechanics simulation.

## Limitations

- Stylized procedural motion; no physics solver, inverse kinematics, motion capture, or learned motion model.
- Balance and foot placement remain approximate; this does not guarantee zero foot sliding.
- The continuity helper checks sampled lean changes, not perceptual naturalness.
- Existing character presets, colors, and default project behavior remain unchanged.
