# NG-30 — Cross-Scene Character and Environment Continuity Audit

## Included
- Compare recurring character IDs against their first appearance across all scenes.
- Detect changes in character preset, stage position, vertical position, scale, and facing.
- Record explicit environment, time-of-day, and weather changes between adjacent scenes.
- Attach a machine-readable `continuity_audit` report to compiled story configuration.
- Keep the audit diagnostic-only: authored scene data is never silently modified.

## Validation scope
Unit tests cover stable recurring characters, preset/position/scale/facing drift, characters absent from intermediate scenes, environment/time/weather transitions, compiler integration, and invalid input.

## Limitations
This is a deterministic metadata audit. It does not identify characters from rendered pixels, compare artwork, infer whether an environment change is narratively appropriate, or automatically repair continuity. Representative rendered samples still require human visual review.
