# 2D Animation Video Skill

Create stylized 2D story, cartoon and explainer videos as MP4 from JSON scene files.

## Versioning

The root `VERSION` file is the single source of truth for the Windows installer version. Update it when preparing a release; CI validates the value and applies it to the installer filename and Windows app metadata.

## Project layout

| Path | What is in it |
|---|---|
| `render.py`, `story.py`, `app.py` | Main commands: render a scene file, turn a script into video, open the Studio app |
| `engine/` | Drawing: characters, animals, places, weather, body and face movement |
| `direction/` | Acting, camera and story planning |
| `audio/` | Sounds, music, mixing |
| `voice/` | Bangla speech, voice profiles, alignment |
| `studio/` | Studio app editor and timeline |
| `qa/` | Checks for rendered video, audio and lip-sync |
| `scripts/` | Render tests and benchmarks |
| `examples/` | Sample scripts and scene files |
| `assets/` | Bundled Bangla font |
| `docs/` | Guides; development notes are in `docs/development/` |
| `tests/` | Automated tests |

`_paths.py` makes the folders importable. In your own Python script, `import _paths` before importing a module from one of them.

## Quick start
Install Python 3.10+ and FFmpeg, then:

```bash
python -m pip install -r requirements.txt
python render.py --preview examples/dialogue_story.json preview.png
python render.py examples/dialogue_story.json output.mp4
```

## From a script
```bash
python story.py examples/story.txt story.mp4
```

## Features
- 16:9 and 9:16 MP4 output, anti-aliased characters
- 6 character presets, 10 arm poses, 6 expressions, timed actions, walking and blinking
- 7 animated environments and 11 props
- Word-highlight captions, speech bubbles for hand-written JSON, typewriter titles, bundled Bangla font
- Story-driven wide, medium and emotional close-up shot selection; two-character and over-shoulder compositions; camera moves and scene transitions (fade, crossfade, slide, wipe, iris)
- Narration plus looping background music with ducking
- Professional audio mixing and mastering: Voice/Music/SFX buses, configurable voice ducking, LUFS normalization, true-peak limiting, background-noise risk screening and post-render audio QA (see [NG-19](docs/development/NG19_AUDIO_MIXING_MASTERING.md))
- Audio-energy and phoneme-timed lip-sync
- Character identity, scale and stage-position continuity across script scenes; deterministic environment layouts
- Contact-sheet preview before rendering

## Recent development status (2026-12-30)

The latest merged development work includes:

- **Bengali alignment diagnostics (NG-56, PR #117):** adds signed boundary bias, duration error, interval IoU and worst-case token examples to the reviewed-reference benchmark. These are timing diagnostics, not proof of phonetic accuracy.
- **Natural character secondary motion (NG-57, PR #118):** adds deterministic, identity-based breathing, torso sway and delayed head counter-motion. Visual tuning and review remain in progress.
- **Natural artwork foundations (NG-58, PR #119):** adds tapered hand silhouettes, initial dog/cat/goat differentiation, varied foreground grass and layered river details.
- **Environment and character refinements (PRs #123–#125):** adds a detailed wooden country fishing boat, refines front-view facial proportions, and integrates compatible human-anatomy, house and market-stall improvements.
- **Lifelike character motion (PR #131):** adds heel-strike/toe-push-off gait timing, grounded stance-foot behavior, idle weight shift, head tilt, talking motion and restrained shading.
- **Shoulder and arm articulation (PR #132):** improves the shoulder-to-sleeve transition and sequences shoulder, elbow and wrist movement with smoother timing.
- **Natural world artwork (PR #133):** expands skies, land, water and poultry; adds layered rural scenery, a country boat with reflections and boatman, and distinct hen/rooster/chick artwork.
- **Human arm and hand movement (PR #134):** adds shoulder/elbow-driven poses, forearm foreshortening, sequential joint movement and articulated finger shapes for relaxed, open, flat, loose and pointing poses.

**Latest verified validation:** the Python CI and 60-second end-to-end rendering workflows both passed on the exact PR #134 head before merge. Python CI also passed on the resulting merge commit on `main`. The automated render is a synthetic test pipeline; it is not a substitute for reviewing a real story video with human narration.

**NG-58 remains in progress.** The merged changes are substantial foundations, not a claim of fully realistic artwork. Full-body human proportions and facial refinement, species-specific animal proportions and gait, road/shop/riverbank perspective and materials, scene-to-scene visual consistency, and native-resolution plus in-motion human review remain open. Passing automated tests does not constitute visual-quality sign-off.

For the detailed remaining work and acceptance gates, see the [Next-Generation Animation Engine Roadmap](docs/NEXT_GENERATION_ROADMAP.md) and [NG-58 natural artwork realism notes](docs/development/NG58_NATURAL_ARTWORK_REALISM.md).
## Bangla speech-to-lip-sync workflow
Install the optional dependencies in `requirements-speech.txt`, FFmpeg, (eSpeak NG comes with `espeakng-loader`). Then run:

```bash
python -m pip install -r requirements-speech.txt
python voice/speech_alignment.py narration.wav --model small --output speech_alignment.json
```

The JSON contains Whisper word timestamps and a `phonemes` timeline. Copy that timeline to the speaking character's `phonemes` field in the scene JSON. Phone intervals are now duration-weighted (vowels generally receive more time than short stops), and common Bengali IPA diacritics/affricates map more reliably to visemes. These are still estimates based on Whisper word timestamps and generic phone weights, **not acoustic forced alignment**. Review timings; Bengali pronunciation is context-sensitive and this pipeline does not promise phoneme-perfect lip-sync.

See [SKILL.md](SKILL.md) for the complete scene format and workflow.

The bundled Noto Sans Bengali font is licensed under the SIL Open Font License (`assets/fonts/OFL.txt`).

## Voice sync in the app
Install `requirements-speech.txt` to time scenes and captions from the narration and add Bengali mouth shapes (the speech model, about 500 MB, downloads on first use). Without it the app estimates timing from text length. The Windows installer includes these packages.

## Preview, editor and speed
The app first shows a still of every scene. Change background, time, weather, camera or the text, then render. Frames are drawn on several CPU cores; set `RENDER_WORKERS=1` to turn that off.

## Automated visual regression comparison

Compare a candidate render with a previously approved reference video:

```bash
python qa/visual_regression_compare.py approved_reference.mp4 candidate.mp4 \
  --sample-interval 1 \
  --contact-sheet artifacts/regression-comparison.png \
  --report artifacts/regression-report.json
```

The comparison reports timestamp-aligned frame differences and flags sampled frames only when both the mean pixel-error and changed-pixel-ratio thresholds are exceeded. Keep approved references versioned and review every baseline update; see [NG-32](docs/development/NG32_AUTOMATED_VISUAL_REGRESSION.md). This sampled pixel comparison is not semantic or perceptual visual understanding.

## Rendered video quality audit

After rendering, run a structural and playback-decode check:

```bash
python qa/media_qa.py output.mp4 --require-audio
```

The JSON report checks that the file contains a valid video stream, verifies audio presence when requested, measures audio/video start-time offset, reports duration differences, and asks FFmpeg to decode the complete file. Silent videos are accepted by default with a warning. A successful automated audit does not replace watching the finished video for visual quality.


## 1-minute end-to-end render test

Run the deterministic full-pipeline render check (requires FFmpeg):

```bash
python scripts/render_duration_e2e.py --duration 60
```

The check builds a multi-scene 640x360, 4-fps story project, generates a synthetic audio test tone, creates a contact-sheet preview, renders the complete MP4, verifies the frame count and approximate duration, requires audio/video streams, and runs the full FFmpeg decode audit. The audio is a test signal, **not Bengali narration or a human voice**. CI uploads the 1-minute MP4, preview and JSON report as artifacts. Automated E2E rendering is intentionally limited to 60 seconds to conserve storage; do not run a 5-minute render unless the user explicitly requests it. This automated render test does not replace visual review or a real Windows installation test.

## Spoken Bangla (optional)
```bash
python -m pip install -r requirements-voice.txt
python story.py examples/story.txt story.mp4 --voice
```
Uses edge-tts, an unofficial client for Microsoft online voices: internet is required and each line is sent to Microsoft.

## Caption OCR and safe-area visual QA

Run optional OCR checks on timestamp-sampled frames (requires FFmpeg and a separately installed Tesseract build with the requested language data):

```bash
python qa/caption_ocr_safe_area.py output.mp4 --languages eng+ben \
  --sample-interval 1 --safe-margin 0.05 \
  --contact-sheet artifacts/caption-ocr-overlay.png \
  --report artifacts/caption-ocr-report.json
```

The report includes recognized words, confidence, pixel bounding boxes, timestamps and safe-area/clipping warnings. Missing Tesseract or Bengali language data is reported as unavailable, not as a passing scan. OCR is sampled and may miss short-lived captions; review the output manually. See [NG-33](docs/development/NG33_CAPTION_OCR_SAFE_AREA_QA.md).


## Subtitle timing and lip-sync metadata QA

Audit compiled scene timing, subtitle overlap, speaker boundary drift, reading-speed heuristics and optional phoneme-to-viseme metadata:

```bash
python qa/subtitle_sync_qa.py scene.json --boundary-tolerance 0.08 \
  --max-chars-per-second 22 --report artifacts/subtitle-sync-qa.json
```

The report distinguishes metadata checks from acoustic and rendered-video verification. Estimated phoneme timing and intended viseme samples do not prove audible lip-sync; review the rendered video with sound. See [NG-34](docs/development/NG34_SUBTITLE_TIMING_LIPSYNC_QA.md).

## Decoded mouth-motion vs audio QA

Analyze the actual decoded MP4 mouth-region pixels against decoded audio energy using the exact story JSON used for rendering:

```bash
python qa/rendered_lipsync_qa.py output.mp4 story.json \
  --sample-fps 12 --max-lag-seconds 0.25 \
  --report artifacts/rendered-lipsync-qa.json
```

The report measures mouth-pixel activity in renderer-derived character ROIs, estimates partial visibility from decoded skin/mouth-palette pixel coverage relative to the strongest sample, combines it with conservative geometric occlusion, compares activity with per-frame audio RMS, and reports bounded cross-correlation and lag. This is a rendered-output signal check, not phoneme recognition or forced alignment. Camera movement, occlusion, profile views and custom artwork can reduce ROI accuracy; human review with sound remains required. The NG-36 analyzer projects each sampled ROI through scene pan, shot framing and animated camera pan/zoom. NG-37 also tracks renderer head bob, timed nods, jumps, profile lean and turn compression. NG-38 estimates foreground-object overlap, excludes heavily occluded samples and reports ROI visibility. NG-39 adds conservative bounds for text, speech bubbles and active subtitle bars; transparent glyph regions and exact bubble silhouettes are not pixel-segmented. This is not phoneme recognition or perceptual certification. See [NG-35](docs/development/NG35_DECODED_MOUTH_AUDIO_QA.md), [NG-36](docs/development/NG36_CAMERA_AWARE_LIPSYNC_QA.md) and [NG-37](docs/development/NG37_HEAD_MOTION_LIPSYNC_QA.md).


## Speech-activity-aware decoded lip-sync diagnostics (NG-41)

The decoded lip-sync report now separates higher-energy (voiced-proxy) windows from quieter windows inside each character's authored speaking intervals. It reports mouth-active rates during both classes, missed mouth activity during higher-energy windows, and unnecessary mouth activity during quieter windows:

```json
{
  "speech_activity": {
    "status": "ACTIVITY_CONTRAST_OBSERVED",
    "voiced_sample_count": 24,
    "quiet_sample_count": 12,
    "mouth_active_rate_during_voiced_audio": 0.83,
    "mouth_active_rate_during_quiet_audio": 0.08
  }
}
```

The split uses adaptive RMS thresholds and renderer mouth-palette activity; it is a diagnostic heuristic, not trained voice activity detection, phoneme recognition, or perceptual lip-sync certification. Background music, ambience, low-volume dialogue and compression can affect classification. See [NG-41](docs/development/NG41_SPEECH_ACTIVITY_LIPSYNC_DIAGNOSTICS.md).


## Temporal mouth-motion stability QA (NG-42)

The decoded lip-sync report now checks the time pattern of visibility-normalized mouth-pixel activity for each character. It reports open/closed sample counts, transition rate, longest open/closed runs and review flags for prolonged held states or rapid flicker:

```bash
python qa/rendered_lipsync_qa.py output.mp4 story.json \
  --sample-fps 12 --report artifacts/rendered-lipsync-qa.json
```

This is a threshold-based temporal heuristic, not phoneme recognition. Intentional held poses, stylized animation, custom palettes and visibility-estimation errors can trigger review flags. See [NG-42](docs/development/NG42_TEMPORAL_MOUTH_MOTION_STABILITY.md).


## Character turn-taking lip-sync QA (NG-43)

The decoded lip-sync report compares each character's visibility-normalized mouth-pixel activity inside and outside authored speaking intervals. It reports speaking/off-turn sample counts and mouth-active rates, and flags excessive mouth activity outside the character's assigned dialogue turns. Missing interval metadata or insufficient visible samples receive explicit review statuses.

This is a read-only heuristic based on authored timing and renderer palette pixels. It does not perform speaker diarization or speech recognition; intentional idle motion and incomplete timing metadata can affect the result. See [NG-43](docs/development/NG43_TURN_TAKING_LIPSYNC_QA.md).


## Phoneme-to-viseme decoded activity QA (NG-44)

When a character has an authored `phonemes` timeline, the decoded lip-sync report groups sampled visemes into open-mouth classes and closed classes (`REST` and `MBP`). It compares visibility-normalized mouth-pixel activity between the two groups and reports sample counts, active rates, threshold and review status. The check is read-only and does not change the timeline or render.

This is an activity-contrast heuristic, not exact mouth-shape recognition, phoneme recognition, forced alignment or perceptual certification. It requires enough visible samples in both classes; see [NG-44](docs/development/NG44_PHONEME_VISEME_ACTIVITY_QA.md).


## Lip-sync turn-taking threshold sensitivity (NG-46)

The decoded lip-sync report checks whether each character's NG-43 turn-taking classification remains consistent across relative mouth-activity thresholds. The `turn_taking.threshold_sensitivity` object reports each tested threshold, speaking/off-turn mouth-active rates, the classification at that threshold, and an overall `THRESHOLD_ROBUST` or `THRESHOLD_SENSITIVE_REVIEW` status. A sensitive result means the heuristic conclusion depends on the selected threshold and needs inspection.

This is supporting evidence only; it does not replace the primary NG-43 classification or the NG-44/NG-45 phoneme and viseme diagnostics. It does not perform face recognition, speaker diarization, phoneme recognition or perceptual lip-sync certification. See [NG-46](docs/development/NG46_LIPSYNC_THRESHOLD_SENSITIVITY.md).


## NG-47 — Viseme transition smoothness QA

The decoded lip-sync report compares adjacent mouth bounding-box width and height at authored viseme changes. Low-visibility samples and pairs separated by large timestamp gaps are excluded. Per-character results include candidate/evaluated transitions, exclusions, missing shape samples, geometry deltas and a review status.

This renderer-specific heuristic is not a perceptual smoothness metric or proof of phoneme correctness. See [NG-47 documentation](docs/development/NG47_VISEME_TRANSITION_SMOOTHNESS_QA.md).


## NG-48 — Per-viseme class shape accuracy QA

The decoded lip-sync report now breaks the NG-45 mouth-shape agreement result down by authored viseme class. Each class reports visible sample count, matched count, match rate, mean log-shape error and an explicit insufficient/review status. This helps isolate which mouth-shape classes need inspection instead of relying only on one aggregate score. The check is read-only and remains a renderer-specific geometry heuristic, not semantic mouth recognition or perceptual lip-sync certification.


## NG-49 — Viseme response timing QA

The decoded lip-sync report estimates how quickly mouth geometry begins to resemble a newly authored viseme after a sampled viseme-class change. Per-transition results include the old/new class, the sampled transition anchor, response delay, and whether a shape response was observed within a bounded window. Low-visibility samples, large timestamp gaps, and missing shapes are excluded or reported separately.

This is a renderer-specific geometry heuristic anchored to the first decoded sample carrying the new authored class. Its time resolution is limited by the sampling rate; it does not identify acoustic phonemes, infer the exact unsampled boundary, or certify perceptual lip-sync. See [NG-49 documentation](docs/development/NG49_VISEME_RESPONSE_TIMING_QA.md).


## NG-50 — Viseme hold stability QA

The decoded lip-sync report checks whether mouth geometry remains consistent during contiguous authored viseme holds. It reports per-run shape error, error drift, match rate, and exclusions for short, low-visibility or missing-shape runs. Large timestamp gaps split runs. This read-only renderer-specific geometry heuristic does not prove phoneme correctness or perceptual lip-sync. See [NG-50 documentation](docs/development/NG50_VISEME_HOLD_STABILITY_QA.md).

## License

The code is released under the [MIT License](LICENSE). The bundled Noto Sans Bengali font keeps its own SIL Open Font License (`assets/fonts/OFL.txt`).
