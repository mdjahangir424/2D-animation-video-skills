# NG-25 — Advanced Group Acting & Multi-Character Coordination

## Included
- Deterministic Bengali/English inference for explicit collective cheering, surprise, attention, and applause cues.
- Explicit script modifiers: `group_cheer`, `group_surprise`, `group_attention`, and `group_applause`.
- Coordinated per-character action timelines with small deterministic stagger, shared focal character, reciprocal focus, and a common event window.
- Scene-level `group_actions` metadata plus renderer-compatible pose/expression/look cues on each participant.
- Validation for participant count/identity, focal membership, event timing, and finite stage positions.

## Usage

```text
রহিম = boy
করিম = man
সালমা = woman
@ village
রহিম (group_applause): আমরা জিতেছি, সবাই হাততালি দিল!
```

A group cue requires at least two speaking characters in the scene. The compiler coordinates the characters that have dialogue roles in that scene.

## Limitations
This is deterministic scripted group blocking, not semantic crowd understanding, personality-aware acting, physical crowd simulation, collision/occlusion avoidance, or automatic staging of silent cast members. The renderer uses existing poses and expression controls. Rendered samples still need visual review.
