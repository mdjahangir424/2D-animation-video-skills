# NG-34 — Subtitle Timing & Lip-Sync QA

## Purpose
Add a deterministic audit for caption intervals, speaker timing, subtitle overlap, reading-speed heuristics, optional phoneme timeline integrity and intended phoneme-to-viseme samples.

## Run
After compiling a story to scene JSON:

```bash
python qa/subtitle_sync_qa.py scene.json --boundary-tolerance 0.08 \
  --max-chars-per-second 22 --report subtitle-sync-qa.json
```

The command accepts either a single scene object or a story config containing `scenes` and `fps`. It emits JSON with scene-level results, caption/speaker boundary deltas, overlap and reading-speed warnings, phoneme coverage, and intended viseme/mouth-shape samples.

## Checks
- Invalid, zero-length, or negative caption and phoneme intervals.
- Caption speaker IDs that do not map to a character.
- Caption start/end drift relative to the matching speaker's speaking interval.
- Same-speaker caption overlaps (error) and cross-speaker overlaps (review warning).
- Configurable caption duration and characters-per-second heuristics.
- Phoneme ownership, overlap, speaking-interval bounds, gaps, caption overlap coverage, and mapped viseme samples.
- Explicit warning when only audio-energy lip-sync metadata exists.

## Limitations
Reading speed is heuristic and does not understand line breaks, language-specific reading behavior, shot composition or display size. The phoneme timeline may be interpolated from Whisper word boundaries and generic phone weights rather than acoustically aligned. Viseme samples describe intended renderer metadata; they do not inspect the decoded video to measure the actual mouth pixels or compare them with the audio waveform. Production sign-off still requires waveform/alignment review and watching the rendered video with sound.

This tool is additive and does not modify scenes or render output.
