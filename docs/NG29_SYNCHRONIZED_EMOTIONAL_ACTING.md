# NG-29 — Synchronized Emotional Acting, Facial Expression and Body Language

## Included
- Map supported happy, sad, angry and surprised dialogue cues to synchronized speaker acting.
- Coordinate expression channels (eye openness, brow lift, squint), arm pose and body lean.
- Add a restrained timed head-nod/blink accent during the emotional beat.
- Blend facial/body controls back to neutral at the end of the beat.
- Preserve explicit script emotion directions and keep NG-28 listener reactions intact.
- Expose scene-level `emotional_performances` metadata for regression checks.

## Validation scope
Planner tests cover supported profiles, synchronized channels, timing bounds and invalid inputs. Story-compiler tests cover inferred emotion, explicit neutral suppression and explicit direction priority. CI rendering validates the integrated pipeline.

## Limitations
This is deterministic procedural cue mapping. It is not learned emotion recognition, audio-prosody analysis, motion capture, or a guarantee of nuanced human acting. Rendered samples still need visual review.
