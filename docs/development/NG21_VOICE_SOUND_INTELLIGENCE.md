# NG-21 — Professional Voice & Sound Intelligence

NG-21 adds deterministic, explainable diagnostics around existing character voice assignments and scene sound design.

## Capabilities
- Voice continuity report checks caption timing and stable speaker-to-profile assignments when assignments are supplied.
- Mix recommendation evaluates configured voice/music gain ratios and flags cases worth auditioning.
- Scene ambience planner reuses the existing environment/time/weather sound rules (birds, water, crickets, rain, wind, thunder).
- Combined project report exposes the three analyses through `voice_sound_intelligence.analyze_project(config, assignments)`.

## Example
```python
from voice_sound_intelligence import analyze_project
report = analyze_project(project_config, {"রাহিম": "voice-id-1", "মা": "voice-id-2"})
```

## Limitations
This is rule-based assistance, not a trained AI model. It does not compare voice embeddings, measure speaker similarity, infer emotion from audio, or measure perceptual dialogue masking. Voice profile IDs are supplied as metadata; no provider request is made. Ambience suggestions are advisory and must be auditioned against the scene. Existing synthesis, renderer defaults, and saved voice profiles are not changed.
