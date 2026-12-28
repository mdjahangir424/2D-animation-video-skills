# NG-24 — Character-to-Character Interaction & Advanced Acting

## Included
- Deterministic, conservative inference for explicit Bengali and English interaction cues: handshake, greeting, handover, high-five, and reassurance.
- A validated interaction event schema with participant IDs, start/end timing, contact-intent metadata, synchronized actor cues, and reciprocal gaze.
- Renderer-compatible arm-pose and expression cues for both participants.
- Unit coverage for supported cues, ambiguous text, timing, participant identity, stage positions, and invalid inputs.

## API

`infer_interaction(text)` returns a supported interaction kind or `None` when wording is ambiguous.

`plan_interaction(kind, initiator, partner, at, duration=0.8, initiator_x=0, partner_x=1)` returns an event with participant IDs, timing, contact-intent metadata, and per-character action cues.

## Limitations
This is deterministic script-cue planning, not semantic scene understanding, skeletal inverse kinematics, collision detection, or physical contact simulation. Handover and handshake are represented by coordinated poses and metadata; the current renderer does not animate a shared prop or guarantee hand-to-hand contact. Visual review of rendered samples remains required.
