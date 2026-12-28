# NG-28 — Advanced Character Emotion & Reaction Intelligence

## Included
- Infer a conservative high-confidence emotion from the existing Bengali/English dialogue cues.
- Give the conversational listener a restrained, distinct reaction: empathy, caution, surprise, or shared joy.
- Use existing renderer-supported expression, arm-pose, gaze, and timed action controls.
- Return the listener to a neutral/resting state at the end of the reaction.
- Expose scene-level `character_reactions` metadata for regression inspection.
- Explicit script emotion directions take precedence over lexical inference.

## Design constraints
The planner runs locally and deterministically. It does not change dialogue ownership, captions, voice assignment, lip-sync, stage positions, or ordinary scenes with no confidently detected emotion.

## Limitations
This is rule-based text-cue inference and scripted listener acting, not learned emotion recognition, sentiment understanding, audio prosody analysis, facial motion capture, or autonomous social reasoning. The existing expression renderer remains stylized. Actual reaction timing and visual quality still require review of rendered samples.
