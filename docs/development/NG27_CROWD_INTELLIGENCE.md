# NG-27 — Advanced Crowd Intelligence & Natural Background Motion

## Included
- Stable per-character behavior profiles selected from character ID plus an explicit seed; no global random state.
- Four subtle supporting-actor patterns: attentive nod, curious glance, blink-and-nod, and subtle acknowledgement.
- Uses existing renderer-supported `head_nod`, `blink`, and bounded `look` cues.
- Curious glances return toward the focal character; timing is staggered and deterministic.
- Scene-level behavior metadata supports inspection and reproducible regression tests.

## Design constraints
The planner adds small actions to silent characters already staged by NG-26. It does not move their stage positions, alter speaking ownership, or change dialogue/lip-sync. A seed can vary a scene while preserving reproducibility.

## Limitations
This is deterministic procedural micro-acting, not learned crowd intelligence, autonomous path planning, physics, collision avoidance, or pixel-level occlusion handling. Profiles are selected from a small rule-based set; actual visual quality still requires rendered sample review.
