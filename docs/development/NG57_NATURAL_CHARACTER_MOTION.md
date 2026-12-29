# NG-57 — Natural Character Secondary Motion & Acting Polish

## Goal

Make the existing stylised 2D characters feel less mechanically rigid by adding restrained secondary motion. The change is additive and preserves existing character art, presets, wardrobe, authored actions, and scene composition.

## Behaviour

- Give each character a stable deterministic motion phase based on its character ID (or name/ID fallback), preventing an entire cast from breathing and swaying in unison.
- Add subtle breathing to the upper body.
- Add low-amplitude torso sway and delayed head counter-motion during idle and gait cycles.
- Keep running and walking tied to their existing gait/counterbalance controls.
- Apply the motion in both front and profile drawing paths.

## Compatibility and constraints

- No changes to scene JSON syntax or existing action keys.
- Existing explicit body lean, balance, stride scale, facial expression, gesture, and lip-sync controls remain in place.
- No palette, wardrobe, preset, or default layout changes.
- Motion is deterministic and bounded; it is not physics, inverse kinematics, motion capture, or a learned model.
- No real-world recordings or external services are required.

## Validation

- Unit tests cover stable per-character output, variation over time, distinct character phases, and bounded gait motion.
- Run Python CI and the existing 1-minute E2E workflow on the feature branch/PR.
- Review the generated contact sheet and rendered sample before treating the visual quality as accepted.
- Do not generate 5-minute MP4 artifacts; do not trigger E2E rendering on pushes to `main`.
