# Next-Generation Animation Engine Roadmap

## Operating rules

- Develop each roadmap increment on a dedicated feature branch created from the latest `main`.
- Keep `main` protected; never merge or push roadmap changes to it without the user's explicit approval.
- Preserve existing script syntax, JSON scene format, Bengali font support, Windows packaging, and current rendering behavior unless a tested additive change is explicitly approved.
- Every milestone must include unit tests, regression tests, a rendered sample, and a review of the actual output. Passing CI alone is not a visual-quality sign-off.
- Storage policy: keep Python tests enabled and limit automated E2E video rendering to 1 minute. Do not generate 5-minute MP4 artifacts unless the user explicitly requests them.
- E2E render workflow runs on feature branch pushes, pull requests targeting `main`, and manual dispatch; it must not run on pushes to `main` after merge. Python CI continues on `main`.
- Keep optional network services optional. Offline/local rendering must remain possible.

## Baseline observed before development

The existing engine already has a Pillow/FFmpeg renderer, dialogue-script compiler, six character presets, gesture and expression timelines, story-driven camera shots, recurring-character stage continuity, Bengali voice generation, estimated phoneme timelines, scene ambience, media decode QA, and a 1-minute E2E render workflow. Older 5-minute workflow references below are historical; 5-minute MP4 artifacts are not part of current validation. Current phoneme timing is estimated rather than forced alignment. The local Streamlit MVP is template-driven and does not semantically understand arbitrary stories or generate custom artwork.

## Milestones

### NG-1 — Story and acting planner (completed; visual review still required)
- Add deterministic Bengali/English beat cue inference.
- Keep explicit author directions higher priority than inferred cues.
- Add unit/regression tests and connect the planner to dialogue compilation.
- Later: semantic scene segmentation, character intent, action blocking, and storyboard review.

### NG-2 — Character performance system (in progress)
- Added deterministic per-preset blink, walk/run cadence, and idle-breathing profiles with validated per-character JSON overrides.
- Added reusable greeting, celebration, reassurance, thinking, and surprise action primitives for the existing action timeline.
- Added walk/run start-stop, side turns, wave/point/clap, happy/sad reactions, and hold/release primitives; walk state now changes through the timeline.
- Added motion timeline validation, recurring-character wardrobe/preset continuity warnings, and conservative silhouette-overlap hints (`motion_audit.py`).
- Added articulated front/profile limb-segment geometry and sampled cross-character limb collision hints; these are geometric estimates, not pixel-perfect collision truth.
- Added a deterministic contact-sheet generator covering all six character presets and idle/wave/point/clap/walk actions; the 1-minute and 5-minute E2E workflows attach the sheet to their artifacts.
- Remaining acceptance gate: inspect the generated contact sheet and actual MP4 renders, record visual findings, and correct any character continuity or motion defects before marking NG-2 complete.

### NG-3 — Storyboard and cinematography planner (in progress)
- Added a deterministic local shot-selection module; narration stays wide, dialogue uses medium, emotional turns use close-up, and explicit author directions override inference.
- Added conversational gaze targets: speakers look toward the nearest conversational partner, and listeners look back using bounded eye-look offsets.
- Added unit and story-compiler regression tests for shot precedence, gaze direction, and partner selection.
- Added deterministic reaction, character-insert, and closing beat classification; reaction shots frame the conversational partner and closing cues return to a wide establishing view.
- Added configurable cubic camera-pan easing and normalized safe-frame geometry checks with landscape/portrait tests.
- Remaining: improve multi-character blocking and verify safe-frame composition with actual landscape and portrait rendered samples; object-specific insert shots remain future work.

### NG-4 — Bengali speech and lip-sync (in progress)
- Added stable `speaker_id` metadata to speaking character objects and dialogue captions; captions carry the acting expression as emotion, while narration is explicitly labeled.
- Added speaker-aware lip-sync QA for caption-to-character ownership, speaking-interval coverage, optional phoneme-to-viseme sampling, and wrong-speaker phoneme detection.
- Updated the Bengali voice-sample workflow to compile a real voiced story, save scene JSON, run speaker-aware QA, render the MP4, and upload the report with the media artifact.
- Added compiler regression coverage for two-character speaker/emotion attribution and narration metadata.
- Existing foundation: Whisper Bengali word timestamps, eSpeak NG phonemization, duration-weighted phone intervals, IPA-to-viseme mapping, and character mouth geometry.
- Added a machine-readable review report for malformed intervals, overlap, word coverage, audio-duration overruns, and speaker attribution.
- Added CSV export of word/phoneme intervals with mapped visemes and speaker IDs for manual review.
- Timing remains estimated inside Whisper word boundaries; this is not acoustic forced alignment. Speaker-specific audio attribution must be supplied/verified by the caller.
- Current limitation: the CI voice sample uses audio-energy mouth motion; its QA validates speaker timing/ownership but does not prove acoustic phoneme alignment or visually certify mouth-to-audio synchronization.
- Added `alignment_benchmark.py` to score normalized word and phoneme intervals against manually reviewed reference timelines, including coverage, label mismatch, boundary MAE/median/p95, and configurable tolerance gates. This is an evaluation harness, not an aligner.
- Added an optional adapter for an externally installed Bengali MFA `align.py` backend. It invokes the aligner, parses Praat long-format word/phone tiers, and exports normalized JSON for the benchmark evaluator.
- Added mocked-backend tests for TextGrid parsing, phone-to-word ownership, malformed timing, output serialization, and missing audio.
- Backend selection: the Bengali MFA model package is an optional, separately installed candidate (CC BY-SA 4.0, gated access, Linux/macOS/WSL2 path); no model weights or third-party code are downloaded or bundled by this project. Review license terms before use.
- Added alignment_goldset.py to validate documented license/permission, explicit recording consent and permitted use, manually verified Bengali transcript, independent annotation review, local audio SHA-256, bounded word/phoneme intervals, and speaker-to-word ownership. Audio is read locally only for checksum verification; it is never uploaded.
- Added a gold-set manifest contract and regression tests for consent, approval, path traversal, checksum mismatch, invalid word ownership, speaker mismatch, and CLI reporting.
- Remaining: assemble a genuinely licensed/consented recording set, obtain independent Bengali phonetics review of word/phone boundaries, then run the optional MFA adapter and benchmark. No real acoustic alignment accuracy is claimed yet.
- Remaining: run the adapter against the real model on reviewed Bengali recordings; build a licensed manually reviewed gold set; measure real alignment accuracy; connect accepted phone timings to per-speaker mouth animation; validate multi-speaker voice consistency and inspect rendered mouth poses.

### NG-25 — Advanced group acting and multi-character coordination (merged to main)
- Added conservative Bengali/English inference for explicit group cheering, surprise, attention, and applause cues.
- Added explicit group direction modifiers and validated group-event metadata with a focal character, shared timing, deterministic stagger, and per-character renderer-compatible actions.
- Integrated group actions into story compilation without changing existing character or interaction planning.
- Added planner and compiler regression tests plus usage/limitation documentation.
- Remaining: inspect actual multi-character rendered samples for visual staging, overlapping limbs, and timing quality; this planner does not perform crowd simulation or collision avoidance.

### NG-26 — Intelligent crowd behavior and background character acting (merged to main)
- Added opt-in staging for silent cast members so ordinary scenes retain their existing composition.
- Added conservative Bengali/English phrase inference for background attention, surprise, applause, cheering, and concern.
- Added deterministic staggered pose, expression, and focal-gaze cues plus scene-level background-reaction metadata.
- Kept background characters separate from dialogue speaker ownership and lip-sync.
- Remaining: inspect actual background-reaction renders for composition and occlusion; this is not autonomous crowd simulation or collision avoidance.

### NG-27 — Advanced crowd intelligence and natural background motion (merged to main)
- Add stable per-character procedural micro-acting profiles selected from character IDs and an explicit seed.
- Vary nods, blinks, and brief gaze shifts while keeping supporting actors oriented toward the focal speaker.
- Use renderer-supported action cues, deterministic timing, and scene-level behavior metadata.
- Preserve stage positions, dialogue ownership, lip-sync, and ordinary-scene behavior.
- Remaining: verify variation and visual subtlety in rendered samples; this is not learned crowd intelligence, path planning, physics, or occlusion avoidance.

### NG-28 — Advanced character emotion and reaction intelligence (merged to main)
- Add conservative Bengali/English dialogue emotion cues for conversational listener reactions.
- Give the listener a timed, restrained response (empathy, caution, surprise, or shared joy) using existing renderer-supported expression, pose, and gaze controls.
- Preserve explicit author-directed emotion priority, dialogue ownership, voice, lip-sync, and ordinary scenes without clear emotion cues.
- Expose scene-level reaction metadata and add planner/compiler regression tests.
- Remaining: render and visually review representative emotional exchanges; this is rule-based text inference, not learned social or multimodal emotion understanding.

### NG-29 — Synchronized emotional acting, facial expression and body language (merged to main)
- Add deterministic emotion profiles that coordinate expression channels, body lean, arm pose, and restrained head/blink accents.
- Apply synchronized acting to the speaking character while retaining NG-28 listener reactions and explicit script-direction priority.
- Return facial and body controls to a neutral/resting state at the end of each emotional beat.
- Expose scene-level emotional-performance metadata and add planner/compiler/render regression tests.
- Remaining: inspect representative rendered samples; this remains procedural cue mapping, not learned emotion recognition or motion capture.

### NG-30 — Cross-scene character and environment continuity audit (merged to main)
- Audit recurring character identity, preset, stage position, scale, and facing across every scene in which the character appears.
- Report continuity drift with scene and character references; do not silently rewrite authored scene data.
- Record explicit environment, time-of-day, and weather transitions between adjacent scenes so intentional changes remain distinguishable from character continuity defects.
- Expose a machine-readable story-level continuity report and add unit/compiler regression tests.
- Remaining: review representative multi-scene renders visually; this is a deterministic metadata audit, not pixel-level identity recognition or automatic environment matching.

### NG-31 — Advanced frame-level visual quality assurance (merged to main)
- Sample rendered MP4 frames at a configurable interval and measure luminance/contrast statistics.
- Flag near-black samples and repeated identical frames as review warnings, preserving intentional fades and static shots.
- Generate timestamped visual contact sheets and attach structured QA reports to 1-minute and 5-minute render artifacts.
- Add tests for moving footage, black frames, frozen frames, missing files, invalid settings, and contact-sheet output.
- Remaining: inspect the generated contact sheets and actual MP4 output; this does not perform semantic artwork review, caption OCR/safe-area verification, or perceptual motion analysis.

### NG-32 — Automated visual regression testing (feature branch; validation pending)
- Compare a new rendered MP4 against a previously approved reference MP4 at configurable, timestamp-aligned sample points.
- Measure per-frame mean absolute grayscale pixel error and changed-pixel ratio; flag frames only when both configured thresholds are exceeded.
- Fail safely for missing inputs, failed extraction, or mismatched sampled frame counts/dimensions.
- Generate side-by-side reference/candidate contact sheets and machine-readable JSON reports.
- Add synthetic-video tests for identical output, deliberate visual changes, mismatched duration, missing files, invalid settings, and report generation.
- Remaining: curate and review approved reference videos for representative stories/settings; synthetic CI tests validate the comparison engine but are not a production visual baseline.

### NG-5 — Environment and asset continuity
- Build reusable environment layouts and layered parallax assets.
- Add asset manifests, deterministic seeds, lighting/weather continuity, and safe placement checks.
- Expand rural Bangladesh locations and props without changing existing presets.

### NG-6 — Audio post-production
- Add dialogue/music/SFX bus controls, loudness targets, ducking diagnostics, clipping checks, and scene ambience transitions.
- Test sync and loudness over short and long renders.

### NG-7 — Render reliability and quality assurance
- Add frame sampling, black/frozen-frame checks, caption-safe-area checks, visual regression artifacts, memory/performance benchmarks, and resumable rendering.
- Keep the 1-minute E2E render as the default CI artifact; do not generate 5-minute MP4s unless the user explicitly requests them.
- Separate structural QA from human visual review.

### NG-8 — Windows Studio productization
- Validate clean installation, launch, rendering, updates, logs, and recovery on a real Windows machine.
- Improve project save/open, scene timeline, preview, asset management, and accessible error messages.
- Do not change installer release/version policy without a dedicated tested change.

### NG-9 — Android hybrid application
- First define a shared project format and capability matrix.
- Use native/local rendering only where device performance allows; use cloud rendering as an optional path.
- Define offline queueing, upload/download recovery, privacy, storage, and cost controls before implementation.
- Android app work is a separate product milestone, not a claim that the current Python skill is already Android-compatible.

## Acceptance gates

A milestone is complete only when:
1. Existing tests pass.
2. New tests cover normal, edge, and invalid input.
3. A representative render is generated and media QA passes.
4. Visual output is reviewed; CI success is not substituted for this.
5. The branch diff is reviewed for compatibility and scope.
6. A draft PR may be opened for review, but no merge to `main` occurs without explicit user approval.

### NG-34 — Subtitle timing and lip-sync QA (merged to main)
- Add deterministic caption interval validation, same-speaker overlap detection, cross-speaker overlap review warnings, and configurable reading-speed heuristics.
- Compare caption boundaries with the attributed character's speaking intervals and report timing drift.
- Validate optional phoneme ownership, interval overlap, speaking bounds and gaps; summarize caption/phoneme coverage and intended viseme samples.
- Keep the audit non-mutating and explicit about audio-energy-only and estimated phoneme timing limitations.
- Validation: 686 tests passed, 2 skipped; 1-minute and 5-minute E2E render workflows passed on the exact PR head.
- Remaining: perform a representative voiced render with human audio/video inspection. Metadata checks do not certify acoustic or decoded-mouth synchronization.


### NG-35 — Decoded mouth-motion vs audio QA (merged to main)
- Analyze actual decoded MP4 frames and audio samples rather than relying only on intended phoneme/viseme metadata.
- Estimate procedural character mouth regions from scene geometry and measure mouth-palette pixel activity over time.
- Compare per-window decoded audio RMS with mouth activity using bounded cross-correlation; report lag, sample count, signal range and review warnings.
- Keep the analysis read-only and explicit about its renderer-specific ROI/palette assumptions.
- Validation: synthetic FFmpeg decoded-video/audio regression tests and exact-head Python plus 1/5-minute E2E CI passed.
- Remaining: inspect a representative real voiced render; improve ROI handling for occlusion and profile head motion. Correlation is not phoneme recognition or perceptual sign-off.

### NG-36 — Camera-aware decoded lip-sync QA (merged to main)
- Recalculate character mouth ROIs per decoded frame rather than using one static scene-coordinate crop.
- Project actor motion through horizontal scene pan, active medium/close-up/two-shot framing, and animated camera pan/zoom using the renderer's transform helpers.
- Account for profile-view mouth placement on the character's facing side.
- Add synthetic regression tests for camera pan/zoom and profile-facing projection.
- Remaining: validate against representative real voiced MP4s; improve profile head lean/nod and partial-occlusion handling. This remains renderer-specific signal QA, not phoneme recognition or human perceptual sign-off.

### NG-37 — Head-motion-aware decoded lip-sync QA (merged to main)
- Project each sampled mouth ROI through the renderer's exact head bob, timed head nod, jump offset, profile body lean, and turn-compression state.
- Mirror renderer-inferred travel-facing/profile state for characters whose position is animated across the scene.
- Add regression tests for timed head nod, profile lean/facing mirror, and preserve existing camera/shot projection coverage.
- Exact-head Python and 1-minute/5-minute E2E CI passed; PR #89 was squash-merged to main.
- Remaining: inspect representative voiced MP4s with sound. Foreground overlap and arbitrary pose geometry remain approximate; this signal check does not recognize phonemes or certify perceptual lip-sync.

### NG-38 — Occlusion-aware decoded lip-sync QA (merged to main)
- Estimate mouth-ROI visibility after later-drawn foreground objects are composited, respecting renderer object order and camera/shot transforms.
- Account for conservative bounds of people, animals, props, primitive shapes and image objects; exclude heavily occluded samples and normalize partial-visibility activity.
- Report minimum/mean visibility, excluded samples and detected occluders.
- Exact-head Python and 1-minute/5-minute E2E CI passed; PR #90 was squash-merged to main.
- Limitation: conservative geometric coverage, not pixel-level silhouette segmentation; text/bubble overlays were not yet masked.

### NG-39 — Text-overlay-aware decoded lip-sync QA (merged to main)
- Estimate text bounds using renderer font metrics, wrapping, active timing and conservative rendered bounds.
- Include active speech bubbles and subtitle/caption bars; apply shot/camera transforms to scene titles and preserve screen-space caption placement.
- Treat text and bubbles as overlays above actors regardless of scene object-list order.
- Exact-head Python and 1-minute/5-minute E2E CI passed; PR #91 was squash-merged to main.
- Limitation: conservative rectangles do not segment transparent glyph pixels or exact rounded-bubble silhouettes.

### NG-40 — Pixel-level mouth visibility QA (merged to main)
- Segment decoded mouth-ROI pixels using the renderer's configured skin tone and burgundy/pink mouth palette.
- Estimate partial character visibility per sample relative to the strongest observed speaker/scene sample, then combine it with NG-39 geometric occlusion bounds.
- Report effective pixel visibility separately from geometric visibility and retain conservative exclusion of heavily obscured samples.
- Add regression coverage for partial pixel coverage, palette recognition and end-to-end report metadata.
- Limitation: color segmentation is not semantic/per-object alpha segmentation; similarly colored foreground artwork and custom palettes can affect accuracy.


### NG-41 — Speech-activity-aware decoded lip-sync diagnostics (merged to main)
- Split decoded audio samples within each authored speaking interval into higher-energy (voiced-proxy) and quieter windows using an adaptive RMS threshold.
- Compare visibility-normalized decoded mouth-pixel activity across both classes; report mouth-active rate during voiced audio, mouth activity during quiet audio, missed-activity rate and unnecessary-activity rate.
- Keep this as a per-character diagnostic alongside NG-35–NG-40 cross-correlation and visibility evidence; do not silently rewrite animation or audio.
- Add regression coverage for correct activity contrast, mouth motion during quiet windows, insufficient classes, invalid inputs and analyzer report integration.
- Limitations: RMS is not a trained voice-activity detector; music, ambience, low-volume speech and compression can affect classification. This does not identify phonemes or certify perceptual lip-sync.
- Storage policy: Python tests remain enabled; E2E video rendering is limited to 1 minute. Do not generate 5-minute MP4 artifacts unless explicitly requested.



### NG-42 — Temporal mouth-motion stability QA (merged to main; PR #96)
- Analyze visibility-normalized decoded mouth-pixel activity over actual sample timestamps.
- Detect prolonged open/closed mouth states and unusually rapid state transitions that may indicate frozen or flickering mouth animation.
- Report per-character state counts, transition rate, longest open/closed runs and a review status alongside NG-35–NG-41 evidence.
- Keep the diagnostic read-only; do not alter story data, audio or animation.
- Add regression tests for normal cycles, stuck-open, stuck-closed, rapid flicker, timestamp-aware run lengths, invalid inputs and decoded-report integration.
- Limitations: threshold-based temporal heuristics can flag intentional held poses or stylized animation; they do not identify phonemes or certify perceptual lip-sync.
- Storage policy: Python tests remain enabled; E2E video rendering is limited to 1 minute. Do not generate 5-minute MP4 artifacts unless explicitly requested.


### NG-43 — Character turn-taking lip-sync QA (merged to main; PR #97)
- Compare each character's visibility-normalized decoded mouth-pixel activity inside and outside authored speaking intervals.
- Report visible speaking/off-turn sample counts and mouth-active rates; flag excessive off-turn activity for human review.
- Preserve the existing NG-35–NG-42 diagnostics and keep the analysis read-only.
- Add regression coverage for clean turn-taking, off-turn mouth motion, missing/insufficient intervals, invalid samples and decoded-report integration.
- Limitations: relies on authored speaker intervals and renderer-specific mouth pixels; intentional idle motion or incomplete metadata can trigger review. This is not speaker diarization, speech recognition or phoneme-level verification.
- Storage policy: Python tests remain enabled; E2E video rendering is limited to 1 minute. Do not generate 5-minute MP4 artifacts unless explicitly requested.


### NG-44 — Phoneme-to-viseme decoded activity QA (merged to main; PR #99)
- Compare visibility-normalized decoded mouth-pixel activity against authored phoneme timelines after mapping phonemes to renderer viseme classes.
- Group open articulatory visemes separately from closed REST/MBP classes; report visible sample counts, mouth-active rates, adaptive threshold and explicit review/insufficient-data statuses.
- Preserve all NG-35–NG-43 diagnostics and keep the analysis read-only.
- Add tests for expected open/closed contrast, missing opening, excessive closed-class motion, missing/insufficient timelines, invalid inputs and decoded-report integration.
- Limitations: checks activity contrast rather than exact mouth-shape geometry; phoneme-to-viseme mappings are broad articulatory approximations, and timing/palette/occlusion errors can affect results. It does not certify pronunciation or perceptual lip-sync.
- Storage policy: Python tests remain enabled; E2E video rendering is limited to 1 minute. Do not generate 5-minute MP4 artifacts unless explicitly requested.


### NG-46 — Lip-sync threshold sensitivity QA (merged to main; PR #98)
- Re-evaluate NG-43 character turn-taking classifications across a bounded sweep of relative decoded mouth-activity thresholds.
- Report per-threshold speaking/off-turn activity rates and whether the classification remains stable or becomes threshold-sensitive.
- Preserve the primary NG-43 classification and the separate NG-44 phoneme activity / NG-45 viseme shape diagnostics; expose sensitivity as supporting evidence and warn when classifications change.
- Keep the analysis read-only and add regression coverage for robust separation, threshold-fragile cases, insufficient samples, invalid settings and decoded-report integration.
- Limitations: heuristic threshold robustness only; results depend on authored speaking intervals, visibility normalization and renderer-specific mouth pixels. This is not semantic mouth recognition, speaker diarization, phoneme correctness or perceptual lip-sync certification.
- Storage policy: Python tests remain enabled; E2E video rendering is limited to 1 minute. Do not generate 5-minute MP4 artifacts unless explicitly requested.


### NG-45 — Viseme shape accuracy QA (merged to main; PR #100)
- Compare decoded mouth geometry with authored viseme classes and report aggregate shape agreement, sample counts, and review status.
- Keep the diagnostic read-only and preserve the existing decoded lip-sync evidence.
- Validation: merged to `main` as PR #100; later NG-48 adds per-viseme-class detail without replacing the aggregate diagnostic.
- Limitation: renderer-specific mouth-palette geometry is not semantic mouth recognition or perceptual lip-sync certification.
- Storage policy: Python tests remain enabled; E2E rendering is limited to 1 minute. Do not generate 5-minute MP4 artifacts unless explicitly requested.

### NG-47 — Viseme transition smoothness QA (merged to main; PR #102)
- Compare decoded mouth geometry across adjacent authored viseme changes.
- Exclude low-visibility samples and pairs separated by large timestamp gaps.
- Report transition counts, exclusions, missing shapes, width/height deltas and review status.
- Read-only; does not alter phoneme timing, viseme mapping, audio or animation.
- Validation: Python CI and 1-minute E2E render/media QA passed on the PR head; squash-merged to `main` as PR #102.
- Limitation: renderer-specific bounding-box heuristic, not perceptual smoothness certification.
- Storage policy: Python tests remain enabled; E2E rendering is limited to 1 minute. Do not generate 5-minute MP4 artifacts unless explicitly requested.

### NG-48 — Per-viseme class shape accuracy QA (merged to main; PR #103)
- Extend the NG-45 aggregate decoded mouth-shape comparison with per-authored-viseme class sample counts, match rates and mean log-shape errors.
- Flag individual classes with weak decoded geometry agreement so one strong class cannot hide a weak class in the aggregate score.
- Preserve NG-45 aggregate results and NG-46/NG-47 diagnostics; keep all analysis read-only.
- Add regression coverage for matching classes, class-specific mismatch, insufficient/missing timelines, invalid features and decoded-report integration.
- Limitations: uses renderer-specific mouth-palette bounding boxes and authored viseme labels; class counts depend on visible decoded samples and timeline coverage. It is not semantic mouth recognition, phoneme correctness or perceptual lip-sync certification.
- Validation: exact-head Python CI #912 and 1-minute E2E #649 passed, including full story render/media QA; squash-merged to `main` as PR #103.
- Storage policy: Python tests remain enabled; E2E rendering is limited to 1 minute. Do not generate 5-minute MP4 artifacts unless explicitly requested.

### NG-49 — Viseme response timing QA (merged to main; PR #104)
- Estimate decoded mouth-shape response delay after sampled authored viseme-class changes by comparing the decoded shape's error against the previous and new renderer viseme profiles.
- Report candidate/evaluated transitions, low-visibility and timestamp-gap exclusions, missing shapes, per-transition response delay, and bounded-window review statuses.
- Preserve NG-45 per-class shape accuracy and NG-47 transition-change diagnostics; keep the new analysis read-only.
- Add regression tests for immediate response, delayed response, unobserved response, missing/insufficient data, invalid timestamps/features, and analyzer integration.
- Limitations: the anchor is the first decoded sample carrying the new authored class, so timing resolution is limited by sample rate; geometry is renderer-specific and does not establish acoustic phoneme correctness or perceptual lip-sync.
- Validation: exact-head Python CI and 1-minute E2E story render/media QA passed; squash-merged to `main` as PR #104.
- Storage policy: Python tests remain enabled; E2E rendering is limited to 1 minute. Do not generate 5-minute MP4 artifacts unless explicitly requested.

### NG-50 — Viseme hold stability QA (merged to main; PR #105)
- Measure decoded mouth-shape agreement and within-run error drift during contiguous authored viseme holds.
- Report candidate/evaluated hold runs, sample counts, duration, mean/max log-shape error, drift, match rate, and exclusions for short runs, low visibility and missing shapes.
- Split runs at authored viseme changes and large timestamp gaps; keep the diagnostic read-only.
- Add regression coverage for stable holds, shape drift, exclusions, invalid inputs and analyzer integration.
- Limitations: renderer-specific mouth-palette bounding-box heuristic; stable geometry does not establish semantic mouth recognition, acoustic phoneme correctness or perceptual lip-sync.
- Validation: exact-head Python CI #932 and 1-minute E2E #667 passed, including full story render and media QA; squash-merged to `main` as PR #105 (merge commit `5fd2b6f2b0671912164c15805abc98f856aea577`).
- Storage policy: Python tests remain enabled; E2E rendering is limited to 1 minute. Do not generate 5-minute MP4 artifacts unless explicitly requested.

### NG-51 — Real Bengali voice-to-decoded-mouth validation (merged to main; PR #107)
- Extend the Bengali voice-sample workflow to analyze the rendered MP4's decoded audio and decoded character-mouth pixels using the exact compiled scene JSON.
- Keep speaker/timeline structural QA and media decode QA, then add decoded mouth/audio correlation and the existing visibility, speech-activity, turn-taking and viseme diagnostics to the same review artifact set.
- Enforce a hard 60-second maximum on the generated voice sample before decoded lip-sync analysis; retain Python tests and do not generate 5-minute MP4 artifacts.
- Upload the compiled scene, audio/video sample, structural QA and decoded lip-sync QA reports together for human review with sound.
- Validation: Python CI #941, 1-minute E2E #674 and Bangla voice sample #28 passed on exact PR head `55764d5e5208e72d14961e141d27889e8cff7c0a`; squash-merged as PR #107 (merge commit `eb4f88bd20137f612236c88e37fe58fde0b2dc92`).
- Limitations: CI TTS audio is generated speech, not a consented human-recording gold set; decoded mouth/audio correlation measures activity timing, not phoneme identity, pronunciation accuracy or perceptual synchronization. Human audio/video review remains required.
- No QA step modifies authored dialogue, voice audio, phoneme timing or animation.

### NG-52 — Consented Bengali human-voice evaluation protocol (merged to main; PR #108)
- Add a local-only runner for licensed/consented Bengali recordings using the existing gold-set provenance, consent, transcript, reviewer and checksum validator.
- Bind the scene to the exact local audio path, verified transcript hash, character name and speaker ID.
- Match reviewed word/phoneme intervals against the current renderer's per-character speaking intervals across scene offsets; the current scene format does not expose per-phoneme mouth-shape tracks.
- When a rendered video is supplied, decode its audio and verify signal identity against the consented source recording with bounded offset tolerance; reject substituted/missing audio before decoded mouth/audio QA.
- Optionally run the existing alignment benchmark and decoded mouth/audio QA after source-audio and coarse speaking-interval checks pass.
- Keep raw human recordings, personal identifiers, consent documents and local reports out of Git and CI artifacts; CI uses synthetic fixtures only.
- Keep automated E2E rendering at 1 minute maximum and create no 5-minute MP4 artifacts.
- Limitations: this validates provenance and coarse dialogue timing, not acoustic phoneme correctness or per-phoneme mouth-shape synchronization. Decoded RMS/mouth-pixel analysis remains renderer-specific activity evidence; human audio/video review is required.

- Validation: exact-head Python CI #973 and 1-minute E2E #704 passed on PR head `fd100cce851b07315ad2abd23937085c5856bf71`; squash-merged to `main` as PR #108 (merge commit `53066fd2bdfc4aa5de4ffa439696e47dd88c8dea`).
- No 5-minute MP4 was generated; Python regression tests remain enabled.

### NG-53 — Per-phoneme viseme timeline contract and provenance QA (merged to main; PR #112)
- Define a backward-compatible per-phoneme timeline contract with stable phone/word identifiers, speaker ownership, scene-relative intervals, and explicit timing provenance (estimated, manually reviewed, or externally forced-aligned).
- Extend speaker-aware QA to validate non-empty word linkage when a phone ID is supplied, speaker ownership, speaking-interval coverage, chronological order, overlap, and allowed provenance labels without silently modifying authored timing.
- Preserve the existing renderer's legacy `{start, end, phoneme}` support and current viseme geometry; additive metadata must not change existing renders.
- Keep estimated Whisper/eSpeak interpolation clearly distinguished from reviewed or externally aligned boundaries. Do not label estimated timing as acoustic forced alignment.
- Use only synthetic fixtures in CI. Any human Bengali recording evaluation remains local and requires documented consent, provenance, transcript review, and checksum verification under NG-52.
- Acceptance: unit/regression tests for valid legacy and enriched timelines, missing/duplicate IDs, speaker mismatch, out-of-order/overlapping intervals, invalid phone bounds, and invalid provenance; Python CI plus the existing 1-minute E2E workflow.
- Limitations: word IDs are carried as traceability metadata but are not yet cross-checked against a canonical transcript inventory; confidence semantics and media-duration bounds also remain future schema work. This milestone does not establish phonetic correctness or perceptual audio-mouth synchronization. Acoustic alignment accuracy requires a separately validated aligner and reviewed Bengali gold set.
- Storage policy: E2E render maximum 1 minute; no 5-minute MP4 artifacts.
\n\n### NG-54 — Transcript inventory, confidence metadata and media-duration bounds (merged to main; PR #113)\n- Add optional scene-level canonical transcript word inventory with unique word IDs, non-empty tokens and valid scene-relative intervals.\n- Cross-check each enriched phoneme's word ID against the canonical inventory and verify optional phone word text matches the canonical token.\n- Define optional producer-scoped confidence metadata: finite score in [0, 1], required source and meaning; do not assume calibration or compare scores across providers.\n- Add optional media duration bounds and reject word/phoneme intervals extending beyond the declared duration.\n- Keep validation read-only and backward-compatible: scenes without the additive inventory/duration fields retain existing QA behavior.\n- Acceptance: unit/regression tests for valid and invalid inventory links, duplicate IDs, confidence metadata, duration overruns and legacy scenes; Python CI and existing E2E workflow capped at 60 seconds.\n- Limitations: confidence is not calibrated probability; declared duration is not independently verified media metadata. No claim of acoustic forced alignment or perceptual lip-sync certification.\n- Storage policy: no 5-minute MP4 artifacts.\n

### NG-55 — Bengali transcript token normalization (merged to main; PR #114)
- Normalize transcript tokens for comparison using Unicode NFC and whitespace trimming/collapse.
- Apply normalization only to canonical transcript-to-phoneme word-text comparisons; never mutate authored scene data.
- Preserve punctuation, spelling distinctions, vowel signs and Bengali orthographic variants; do not transliterate, stem, strip punctuation or claim phonetic equivalence.
- Report the normalization policy in validation output.
- Acceptance: regression tests for Bengali canonical Unicode equivalence, whitespace handling, punctuation preservation and distinct-token mismatches; Python CI and the existing E2E workflow capped at 60 seconds.
- Validation: Python animation skill CI and the 1-minute E2E story render passed on the PR head; squash-merged to `main` as PR #114 (merge commit `0b5807ff7c0b385d8e130b5bec3b0ce7223853ab`).
- Limitations: NFC handles canonical Unicode equivalence only; it does not resolve Bengali spelling variants, pronunciation, tokenization or acoustic alignment.
- Storage policy: no 5-minute MP4 artifacts.


### NG-56 — Bengali alignment quality diagnostics (merged to main; PR #117)
- Extend the existing reviewed-reference benchmark with signed start/end boundary bias, duration MAE, interval intersection-over-union (IoU), and per-token boundary error examples.
- Keep the benchmark read-only: compare normalized aligner output with a manually reviewed reference; never rewrite source audio, transcript, reference annotations, or authored phoneme timing.
- Report aggregate metrics and the ten worst boundary examples per tier so systematic early/late drift and interval-shape errors are visible.
- Preserve existing coverage, label mismatch, invalid interval, missing/unexpected ID, MAE/median/p95, and configurable acceptance gates.
- Use synthetic fixtures in CI only. Real Bengali audio evaluation remains local and requires NG-52 consent, provenance, independent review and checksum validation.
- Acceptance: tests for signed bias, duration error, overlapping/non-overlapping IoU, worst-example ordering, existing coverage gates, and CLI JSON output; Python CI and existing 1-minute E2E workflow only.
- Limitations: interval overlap and timestamp error are diagnostic metrics, not phonetic correctness or perceptual lip-sync certification. A real reviewed Bengali gold set and human audio review remain required.
- Storage policy: no 5-minute MP4 artifacts; no human recordings or private annotations in Git/CI.


### NG-57 — Natural character secondary motion and acting polish (in progress)
- Add deterministic, per-character phase variation for subtle breathing, upper-body sway, and delayed head counter-motion so characters do not move in mechanical unison.
- Integrate secondary motion into front and profile character drawing while preserving existing character presets, wardrobe, authored poses, dialogue ownership, lip-sync, scene positions, and camera behavior.
- Keep motion amplitudes bounded and restrained; walking/running retain gait-driven counterbalance, while idle motion remains subtle and reproducible across machines.
- Add regression tests for deterministic identity-based variation, temporal movement, bounded amplitudes, and unchanged legacy body-mechanics controls.
- Acceptance: Python CI and the existing 1-minute E2E story render on the feature branch/PR; inspect the generated contact sheet and rendered sample for visible but non-distracting motion.
- Limitations: procedural stylized motion only; no physics solver, inverse kinematics, motion capture, learned animation model, or guarantee of perceptual naturalness. Visual review remains required.
- Storage policy: no 5-minute MP4 artifacts; do not trigger rendering on pushes to `main`.


### NG-58 — Natural human, animal, and environment artwork realism (highest priority; in progress)
- Prioritize perceptual artwork quality before adding further secondary-motion features: the 2D output must read as intentionally designed, natural artwork rather than generic primitive shapes.
- Human anatomy and posing: improve head/face proportions, neck/shoulder transitions, torso and pelvis structure, articulated upper/lower arms and legs, elbows, wrists, anatomically plausible hands with palm, thumb and individually readable fingers, and feet/shoes. Ensure hand silhouettes remain convincing across front/profile views, gestures, held props, and scale changes. Initial implementation now replaces circular hand markers with tapered palms, four staggered fingers and an opposing thumb; pointing poses extend the index finger and profile hands are narrowed. Phase 2 adds tapered upper/lower limb segments with explicit elbow/knee joint volume, a shaped shoulder-to-waist-to-pelvis torso silhouette, and a regression check for long-hair face layering. The next incremental pass replaces oval shoe markers with distinct front/profile heel-to-toe silhouettes and a sole edge. A later front-view torso pass now replaces the box-like shirt body with a symmetric shoulder-to-waist-to-hip contour; regression coverage checks the narrower waist and deterministic sway offset. Native-resolution visual review remains required. Visual review is still required; facial/head anatomy, ankle transitions, and hand-to-prop contact remain open.
- Animal design: give each supported species a distinct, recognizable anatomy and silhouette (head/muzzle/beak, ears/horns, torso, joints, paws/hooves/wings/fins/tail), with species-appropriate proportions, surface markings and locomotion. Do not reuse a generic quadruped body for all animals. Initial dog/cat/goat differentiation now includes distinct tail profiles, dog muzzle/nose, cat muzzle/whisker cues and goat beard/horn cues; species-specific proportions and gait refinement remain.
- Environment and prop artwork: develop coherent layered scenes with perspective, scale, depth, natural variation and material cues for grass, trees, foliage, fields, roads, paths, shops, houses, boats, rivers and water edges. Add context-aware details and avoid repetitive flat primitive patterns. Initial work adds deterministic varied grass blades in park/village foregrounds and layered river bands with moving highlights; a dimensional house prop adds a shaded side wall, layered roof planes, framed windows, door panel and foundation; market stalls add layered striped canopies, timber supports, counters, produce baskets and fruit highlights. Road/boat detail and full scene perspective remain.
- 2D art direction: establish a consistent visual style, line weight, shape language, palette, lighting/shadow, texture density and foreground/midground/background separation across characters, animals, props and environments.
- Animation quality: preserve model proportions and identity across poses, camera shots and adjacent frames; use articulated joint motion, contact/weight cues, overlap, anticipation and follow-through. Artwork must remain readable and stable during motion, not only in a still frame.
- Build a representative visual benchmark: front/profile/three-quarter human poses and hand gestures; supported animal species in idle/walk; rural/urban scenes with grass, road, shop, river and boat; close-up and wide shots. Review rendered images/contact sheets manually in addition to automated regression tests.
- Acceptance gates: add anatomy/silhouette and scene-composition tests where measurable; Python CI plus the existing 1-minute E2E render on the feature branch/PR; visually inspect outputs at native resolution and in motion. CI passing alone is not visual sign-off.
- Constraints: preserve scene JSON compatibility, existing script syntax, Bengali text, character IDs/wardrobe/voice/lip-sync, camera and Windows packaging. Make changes additive and staged by renderer subsystem. Keep offline rendering supported.
- Storage policy: only 1-minute E2E renders; no 5-minute MP4 artifacts unless explicitly requested. Never trigger E2E rendering on pushes to main.

## Verified implementation update — 2026-12-30

This dated update records merged work and validation observed in GitHub. It supplements the milestone history above; it does not mark NG-58 or the overall roadmap complete.

### Merged changes

- **PR #131 — Lifelike character motion:** adds heel-strike and toe-push-off gait timing, stance-foot grounding, idle weight shift, head tilt, talking motion, and restrained shading on limbs, clothing and face.
- **PR #132 — Shoulder and arm articulation:** blends sleeves into the shoulder silhouette and sequences shoulder, elbow and wrist movement with smoother, minimum-jerk timing.
- **PR #133 — Natural world artwork:** adds a nature-rendering module and expands sky, land, water and rural scenery; includes a country boat with boatman/reflections and distinct duck, hen, rooster and chick artwork.
- **PR #134 — Natural arm and hand movement:** authors poses using shoulder and elbow angles, keeps elbows outside the torso, applies forearm foreshortening for forward folds, sequences joint movement, and bends fingers across three joints for relaxed, open, flat, loose and pointing shapes.

### Verified CI status

- The Python animation-skill CI workflow completed successfully on the exact PR #134 head.
- The 60-second End-to-End Story Rendering workflow completed successfully on the exact PR #134 head.
- After merge, Python CI also completed successfully on the resulting `main` merge commit.
- These results establish automated workflow success only. They do not establish visual realism, acoustic lip-sync accuracy, or production readiness. Review actual rendered frames and motion at native resolution before signing off.

### NG-58 remaining acceptance work

NG-58 remains the highest-priority artwork milestone and is still in progress. The following work remains open:

- **Human anatomy:** refine full-body proportions and joint transitions, facial/head anatomy across presets and expressions, ankles/feet, hand-to-prop contact, and front/profile/three-quarter poses. Review the new articulated arm and finger poses in actual renders.
- **Animals:** refine species-specific body proportions, jointed gait and surface detail for every supported species; inspect idle and walking motion at native render size.
- **Environments and props:** improve road, shop, boat and riverbank perspective, material definition, depth and scale; inspect houses, market stalls and rural scenes in complete compositions.
- **Art direction and continuity:** check consistent line weight, palette, lighting, texture density, character identity and environment continuity across adjacent scenes and camera shots.
- **Visual sign-off:** produce representative contact sheets and a short story render, inspect native-resolution stills and moving footage, record defects, and fix them before declaring the milestone complete.

### Validation and storage rules reaffirmed

- Run Python CI and the existing **60-second** end-to-end render on feature branches and pull requests.
- Do not generate 5-minute MP4 artifacts unless the user explicitly requests them.
- Do not trigger the end-to-end render workflow on pushes to `main`.
- Preserve existing scene JSON, script syntax, Bengali text, character identity/wardrobe/voice/lip-sync, camera behavior, offline rendering and Windows packaging.
- Keep changes on a dedicated feature branch until the user explicitly approves merging to `main`.

Older milestone notes that mention a 5-minute E2E workflow are historical records; the current storage policy above takes precedence.
