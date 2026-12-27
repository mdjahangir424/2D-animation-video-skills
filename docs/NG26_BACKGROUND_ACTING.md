# NG-26 — Intelligent Crowd Behavior & Background Character Acting

## Included
- Deterministic Bengali/English phrase inference for background attention, surprise, applause, cheering, and concern.
- Explicit `background_react` direction modifier to opt a scene into staging silent cast members.
- Silent cast members are rendered as smaller supporting characters, with no dialogue or lip-sync ownership.
- Background reactions receive staggered renderer-compatible pose, expression, and gaze cues aimed at the focal speaker.
- Scene-level `background_reactions` metadata and validation tests.

## Usage

```text
রহিম = boy
করিম = man
সালমা = woman
@ village
রহিম (background_react): সবাই হাততালি দিল!
করিম: দারুণ!
```

The modifier is opt-in. Silent cast members are staged only in scenes containing this modifier; ordinary scenes retain their previous object list and layout. The reaction phrase selects a specific response when recognized; otherwise the default is attentive listening.

## Limitations
This is deterministic supporting-character blocking, not semantic crowd understanding, autonomous personality, crowd physics, collision avoidance, or dense crowd rendering. It stages silent characters already declared in the script; it does not invent new crowd members. Review rendered samples for composition and occlusion.
