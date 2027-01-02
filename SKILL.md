---
name: 2d-animation-video
description: Create 2D cartoon story and explainer MP4 videos from JSON scenes, with Bangla text, talking characters, gestures, captions and sound, plus motion graphics videos (animated text, charts, templates, transitions). Use for animated stories, social videos, explainers, intros, promos and lower thirds.
compatibility: Python 3.10+, Pillow (with libraqm for Bangla), FFmpeg
---

# 2D Animation Video Skill

Run all commands from this skill's folder (or use full paths to `render.py`).

## Setup (once)

```bash
python scripts/install_skill.py --check      # shows what is missing
python -m pip install -r requirements.txt    # Pillow
```

FFmpeg must be on `PATH`. Bangla text needs Pillow with raqm; if the check reports it missing,
fix that before rendering Bangla. Write scripts and videos to the user's working folder, not into
this skill's folder.

## Motion graphics (titles, charts, promos, explainers)

For videos without cartoon characters use `motion.py`, and read [docs/MOTION_GRAPHICS.md](docs/MOTION_GRAPHICS.md)
for the project format. Start from `examples/motion_showcase.json`.

```bash
python motion.py --preview project.json sheet.png   # view the sheet before rendering
python motion.py project.json out.mp4
python motion.py --list
```

## Quickest path: a dialogue script
For dialogue stories write a script instead of JSON (see `examples/story.txt`):

```
রাহিম = boy                  cast: name = preset
@ field | morning | rain     scene: environment | time | weather
+ goat                       animal
* cow                        sound effect at this point
সকালে রাহিম মাঠে গেল।          narration, shown as a caption
রাহিম (happy, wave): মা!       spoken caption; directions: expression, arm pose,
                             closeup, medium, jump, sit, stand, hold book
মা: এসো। {voice/ma.wav}        optional recording for the line
```

`python story.py script.txt sheet.png` previews, `python story.py script.txt video.mp4` renders;
add `--portrait`, `--music file`, or output `.json` to fine-tune by hand. Line timing without a
recording is estimated from word count, and the video then has no speech audio.
At most 4 speakers per scene.

For spoken Bangla add `--voice` (`python -m pip install -r requirements-voice.txt`). Lines without
a recording get a voice that fits the character, with lip movement. It uses edge-tts, an unofficial
client for Microsoft's online voices: it needs the internet and sends the text to Microsoft, so
confirm with the person first.

### Automatic dialogue acting cues

Dialogue scripts infer conservative Bengali/English facial expressions and gestures from clear text cues (for example, happiness, sadness, surprise, greetings, pointing and thinking). Explicit directions such as `(sad, think)` always override inference. Affirmative phrases can add a subtle head nod. Ambiguous dialogue keeps the existing safe defaults; this is deterministic local inference, not an LLM or unrestricted semantic story-understanding system.

### Character performance profiles and action primitives

Each built-in character preset now has a deterministic performance profile for blink cadence, walk/run rhythm, and subtle idle breathing. Scene JSON can override these values per character with a `performance` object (`blink_period`, `blink_offset`, `walk_speed`, `run_speed`, `idle_breath`); unsupported keys and unsafe values are rejected. Existing explicit character fields continue to take priority. The `performance.py` module also exposes reusable `greeting`, `celebrate`, `reassure`, `thinking`, and `surprise` action primitives that expand into the existing renderer action timeline. These are procedural templates, not learned motion capture.

The action timeline also supports reusable `walk_start`, `walk_stop`, `run_start`, `run_stop`, `turn_left`, `turn_right`, `wave`, `point`, `clap`, `happy_reaction`, `sad_reaction`, `hold_book`, and `release_item` primitives through `performance.expand_primitive(name, at)`. Walk/run state changes are applied by the character timeline rather than requiring a static object flag.

Run `python qa/motion_audit.py project.json` to check action timing and review recurring-character identity/wardrobe changes and approximate character silhouette overlaps. Overlap hints are conservative broad-phase estimates, not pixel-accurate limb collision detection; inspect the rendered frames before accepting a composition.

### Automatic story-driven camera shots
Script rendering now selects framing from the story beats automatically:
- Narration uses a wide shot to establish or re-establish the environment.
- Ordinary dialogue uses a medium shot focused on the speaking character.
- `sad`, `angry`, and `surprised` dialogue directions trigger a close-up with a subtle push-in.
- Repeated lines by the same character keep the current framing; the compiler avoids redundant cuts.
- Explicit `(medium)`, `(closeup)`, `(two_shot)` or `(over_shoulder)` directions override the automatic choice for that line.
- `two_shot` frames two named characters together; `over_shoulder` uses a tighter two-character conversational composition. Both require at least two characters. Current flat character artwork does not draw true back-facing/three-quarter shoulder silhouettes, so this is a framing treatment rather than a physically accurate over-the-shoulder perspective.

This automatic shot selection applies to scripts. Hand-authored JSON can continue to define its own `shots` timeline.

### Storyboard and conversational gaze planner

The dialogue compiler uses a deterministic local cinematography planner. Narration establishes the environment with a wide shot, ordinary dialogue uses a medium shot, and clear emotional turns use a close-up. Explicit `(medium)`, `(closeup)`, `(two_shot)`, and `(over_shoulder)` directions remain authoritative. At render time (`engine/conversation.py`, for scripts and JSON scenes alike) people with `speaking` intervals turn their heads to each other, the speaker nods with the sentence while keeping eye contact, and listeners nod back. Set `look` (-32 to 32, screen direction; `0` faces the camera) on a person to direct the gaze yourself. This is rule-based shot planning, not semantic understanding of arbitrary prose.

The planner also recognizes explicit `(reaction)`, `(insert)`, and `(closing)` beat directions, plus conservative closing phrases such as `দিনের শেষে`. Reaction beats cut to the conversational partner, character inserts use a close-up of the speaking character, and closing beats return to a wide establishing view. These insert shots are character-focused; object-specific insert framing is not yet supported. Explicit camera framing directions still take precedence.

Camera pans accept an `easing` value, including `linear`, `ease_in`, `ease_out`, `smooth`, and `ease_in_out_cubic`. The local `safe_frame_contains` helper checks subject bounds against configurable normalized margins for both landscape and portrait dimensions; automated geometry checks do not replace reviewing rendered samples.



### Speaker and emotion metadata for Bengali dialogue

The dialogue compiler exports a stable `speaker_id` on each speaking character and
caption. Dialogue captions also include `speaker` and `emotion` fields; emotion
matches the expression selected by the acting planner and explicit directions.
Narration is marked with `speaker: "narrator"`, a null `speaker_id`, and neutral
emotion. This metadata supports later forced-alignment review and multi-speaker
voice QA; it does not perform diarization or prove that a voice belongs to a
character. Verify speaker attribution when preparing recordings.

### Character and environment continuity
- A named character keeps a stable `character_id`, preset, stage slot, and scale across script scenes, even when the set of speaking characters changes.
- Declare the full cast before the scenes (for example, `রাহিম = boy`, `মা = woman`, `দাদু = elder`). Characters keep their cast-order positions; characters who do not speak in a scene are not drawn in that scene.
- Reusing the same environment preset (for example, `@ village`) recreates the same deterministic scenery layout. Time, weather, and animation still change naturally.
- Hand-authored JSON controls object appearance and positions directly; keep the same named character's preset and colour fields consistent between scenes when continuity is required.


## Sound

Script videos get the natural sound of each place (birds, water, crickets, rain, wind)
automatically. **Background music is off by default.** To turn the built-in music on, set
top-level `"builtin_music": true` in scene JSON; then `~ calm`, `~ happy`, `~ sad` or `~ none`
(`mood` in JSON) picks a scene's music. A top-level `music` file plays your own music instead.

The finished mix is brought to about -14 LUFS (raised by at most 12 dB) with peaks limited.

## Workflow
1. Confirm topic, duration, aspect ratio (1280x720 or 720x1280), language and narration.
2. Storyboard scenes of 3-8 seconds: one setting, one or two characters, one idea each.
3. Write UTF-8 scene JSON (start from `examples/dialogue_story.json`).
4. Check the look: `python render.py --preview scene.json sheet.png` and **view the sheet**.
   Fix overlaps, clipped text and characters standing off the ground.
5. Render: `python render.py scene.json output.mp4`.

## Top level
`width`, `height`, `fps` (24 or 30), `scenes`; optional `audio` (narration), `music`
(loops, ducks under narration), `music_volume` (default 0.18), `font`.
A Bangla font is bundled, so `font` is normally unnecessary.

## Scene
- `duration` (seconds)
- `environment`: `park`, `village`, `river`, `room`, `classroom`, `city`, `night`, `field`
  (paddy), `forest`, `beach`, `market` (haat);
  or `background` (colour or `{"type":"gradient","top":..,"bottom":..,"glow":{..}}`)
- `background_objects`, `objects` (drawn in order)
- `camera`: `{"from":{"zoom":1},"to":{"zoom":1.1,"x":0,"y":20}}`
- `transition`: `{"type":"fade"|"crossfade"|"slide"|"wipe"|"iris","duration":0.5}`
- `weather`: `rain`, `storm` (lightning), `snow`, `leaves`, `fog`; `weather_amount` (default 1)
- `time`: `day`, `morning`, `sunset`, `night`, or `{"from":"day","to":"night"}` over the scene
- `pan`: `{"from":0,"to":500,"start":0,"end":4}` moves the camera sideways in pixels with
  parallax. Object x positions are world positions, so place later arrivals beyond the frame
- `sounds`: `[{"at":1.5,"name":"thunder","volume":0.7}]`; synthesised: `rain`, `thunder`, `wind`,
  `birds`, `footsteps`, `pop`, `whoosh`, `applause`, `water`, `cow`, `dog`, `cat`, `goat`, `duck`,
  `rooster`, `hen`, `chick`, `crickets`, `leaves`, `frogs`, `owl`, `crowd`, `traffic`, `splash`, `bell`, `step`.
  Story scripts add place ambience, animal calls and a scene swish; `"auto_foley": true`
  adds a footstep for each step of a walking person
- `shots`: `[{"at":0,"shot":"wide"},{"at":2,"shot":"closeup","target":"mitu"}]` cuts between
  `wide`, `medium`, `closeup`, `two_shot` and `over_shoulder` (the last two require distinct `target` and `target2` character names; add `"push":0.1` for a smooth creep-in); `camera` applies only during wide shots
- `captions`: `[{"start":0.3,"end":2.5,"text":"..."}]`; word highlight is spread evenly over
  the interval, so it is approximate

Times are relative to the scene.

## Objects
Any numeric value can animate: `"to": {"x": 800}, "start": 0, "end": 2, "easing": "smooth"`.

### person
`x`, `y` (feet), `size` (about 0.55 x frame height for landscape).
- `preset`: `boy`, `girl`, `man`, `woman`, `elder`, `teacher`, and the village cast `farmer` (কৃষক),
  `fisherman` (জেলে), `bou` (গ্রামের বউ), `dadi` (দাদি), `rakhal` (রাখাল), `kishori` (কিশোরী)
- 50 more working people (fishing, weaving, garment and poor families, trades): see
  [docs/CHARACTERS.md](docs/CHARACTERS.md) for the preset names
- colours: `shirt`, `pants`, `hair`, `skin`; `facing`: 1 or -1
- `arm_pose`: `swing`, `idle`, `wave`, `point`, `think`, `cheer`, `shrug`, `explain`, `clap`, `hands_on_hips`
- `expression`: `smile`, `happy`, `neutral`, `sad`, `angry`, `surprised`
- `actions`: `[{"at":2,"arm_pose":"wave","expression":"happy"}]`, poses blend smoothly
- walking and facing are automatic while `to.x` animates; a walking person turns to profile
  unless `view` is set
- `view`: `front` or `side` (profile); turns are animated when `view` or `facing` changes in `actions`
- `gait`: `walk` or `run` (a runner moving with `to.x` turns to profile)
- `hold`: `book`, `ball`, `flower`, `cup`, `phone`, `bag`
- `sit: true`, or `{"at":2,"sit":true}` in actions; a stool is drawn unless `seat: false`
- jump: `{"at":1.5,"jump":0.25,"duration":0.6}` (height as a fraction of size)
- `name`: lets camera shots target this character
- talking: `speaking: [[start,end]]`; or `lip_sync: true` with top-level `audio`; or `phonemes`.
  With two characters and one narration, give each its own `speaking` intervals.

### animal
`name`: `cow`, `goat`, `cat`, `dog`, `duck`, `hen`, `rooster`, `chick`, `fish`, `butterfly`; `x`, `y` (ground), `size`,
`facing`, `color`; legs move while `to.x` animates.

### Others
- `text`: `text`, `size`, `color`, `max_width`, `stroke`, `stroke_color`, `weight`,
  `typewriter` (seconds to reveal word by word)
- `bubble`: `text`, `x`, `y`, `tail_x`, `tail_y`, `show`, `hide`
- `prop`: `name` (`tree`, `house`, `cloud`, `sun`, `moon`, `boat`, `bird`, `table`, `book`,
  `ball`, `flower`), `x`, `y` (base), `size`, `color`
- `circle`, `rect`, `image` (`src`, `w`, `h`)

## Bangla speech alignment (optional)
```bash
python -m pip install -r requirements-speech.txt
python voice/speech_alignment.py narration.wav --model small --output speech_alignment.json
```
Needs FFmpeg. eSpeak NG comes with `espeakng-loader` when none is installed. Copy the `phonemes` list to the speaking
character, converting times to scene-relative. Timings are estimates from Whisper word
timestamps, **not forced alignment**; review them and do not promise phoneme-perfect lip-sync.


For a structured review report and editable CSV timeline, call the diagnostic helpers after
alignment (for example, from a Python script):

```python
from speech_diagnostics import diagnose_timeline, export_review_timeline

report = diagnose_timeline(result["words"], result["phonemes"], duration=audio_seconds)
Path("speech_review.json").write_text(
    json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8"
)
Path("speech_timeline.csv").write_text(
    export_review_timeline(result["words"], result["phonemes"]), encoding="utf-8"
)
```

The report flags invalid intervals, overlapping phones, low word coverage and phones
past the audio duration. CSV rows include the mapped viseme and optional `speaker_id`
(or `speaker`) when the source timeline provides it. These are structural review tools,
not acoustic forced alignment or automatic diarization; verify speaker attribution and
mouth timing against the actual recording.

## Render speed

Frames are drawn on up to 8 CPU cores. Set `RENDER_WORKERS` to change the number (`1` turns it off).
A script that calls `render.main` directly needs an `if __name__ == "__main__":` guard.

## Limits
Flat vector-style characters in front and profile views only (no three-quarter or back view). No generated artwork:
use `image` objects for custom art.

## Automated rendered-media QA

After rendering, audit the MP4 before delivery:

```bash
python qa/media_qa.py output.mp4 --require-audio
```

The report verifies stream presence and dimensions, checks the audio/video start-time offset (default maximum 0.25 seconds), reports duration mismatch, and decodes the complete file through FFmpeg to detect corrupt frames or packets. Omit `--require-audio` for intentionally silent output. Automated checks cannot judge story quality, character appearance, visual continuity, or whether lip movements look correct; watch the output as a separate review step.


## 1-minute and 5-minute end-to-end render tests

Run the deterministic full-pipeline render checks (requires FFmpeg):

```bash
python scripts/render_duration_e2e.py --duration 60
python scripts/render_duration_e2e.py --duration 300
```

These checks build multi-scene 640x360, 4-fps story projects, generate a synthetic audio test tone, create a contact-sheet preview, render the complete MP4, verify exact frame count and approximate duration, require audio/video streams, and run the full FFmpeg decode audit. The audio is a test signal, **not Bengali narration or a human voice**. CI uploads the MP4, preview and JSON report as artifacts. This automated render test does not replace visual review or a real Windows installation test.


## Character motion diagnostics and visual regression

Run the motion audit against a scene JSON project:

```bash
python qa/motion_audit.py project.json
```

The audit validates action timelines, reports recurring-character identity changes,
and provides both broad silhouette-overlap hints and sampled articulated limb-segment
collision hints. Limb geometry follows the current front/profile character rig, but
these are geometric estimates; inspect the generated render before changing blocking.

Generate a repeatable character action contact sheet across all built-in presets:

```bash
python qa/visual_regression.py --output artifacts/ng2-character-contact-sheet.png
```

The end-to-end GitHub Actions workflow also attaches this sheet to its 1-minute and
5-minute render artifacts. Automated sheets make regressions easier to compare; they
do not replace review of the actual MP4 output.


## Forced-alignment evaluation (benchmark only)

The optional `alignment_benchmark.py` command compares normalized aligner output
against a manually reviewed reference JSON. Both files use `words` and `phonemes`
arrays; each interval should have a stable `id`, a label (`word` or `phoneme`),
and finite positive `start`/`end` seconds. The hypothesis may include an
`aligner` name and the reference may include a `reference_id`.

```bash
python voice/alignment_benchmark.py gold.json candidate.json --tolerance-ms 50 --minimum-coverage 0.95
```

The report includes missing/unexpected IDs, invalid intervals, label mismatches,
coverage, start/end/boundary mean absolute error, median and p95 boundary error,
and the percentage of boundaries inside the tolerance. The default gate requires
95% interval coverage, exact labels, and at least 95% of compared boundaries
within the configured tolerance (50 ms by default). These are benchmark thresholds,
not a claim that all Bengali phonemes can be aligned to that accuracy. A trustworthy benchmark needs manually reviewed audio annotations,
multiple speakers, dialects, speaking rates, and clean/noisy recordings. This
module scores an aligner; it does not perform forced alignment.


## Optional Bengali forced alignment backend

The optional `bengali_forced_aligner.py` adapter can call a separately installed
Bengali Montreal Forced Aligner package that exposes `align.py`. It writes the
UTF-8 transcript to a temporary `.lab` file, invokes the external aligner, parses
Praat long-format TextGrid `words` and `phones` tiers, and exports normalized
JSON compatible with `alignment_benchmark.py`.

```bash
python voice/bengali_forced_aligner.py narration.wav "বাংলা ট্রান্সক্রিপ্ট এখানে" \
  --aligner-script /path/to/montreal_forced_aligner_bangla/align.py \
  --output aligned.json
python voice/alignment_benchmark.py gold.json aligned.json
```

The adapter does not download model weights, install Kaldi, or bundle third-party
assets. One candidate backend is the gated `chaos24/montreal_forced_aligner_bangla`
model package (CC BY-SA 4.0); users must review and accept its access and license
terms, provide attribution, and share adaptations under the same license. Its
published installation path requires Linux/macOS or WSL2 because a native Windows
Kaldi build is not provided. Keep it optional and separately installed. Alignment
output is still a hypothesis: manually inspect TextGrid boundaries and compare
against reviewed gold audio before using phone timings for character mouth motion.


### Curated Bengali alignment gold sets

Before comparing forced aligners, validate recording provenance, consent, transcript, independent annotation review, audio checksum, word/phoneme intervals and speaker ownership:

    python voice/alignment_goldset.py datasets/bn-rural-001/manifest.json -o validation.json

See docs/BENGALI_ALIGNMENT_GOLDSET.md for the manifest contract. Keep private audio out of Git; the validator reads it locally only to verify SHA-256 and never uploads it. A passing report is structural validation, not proof of linguistic annotation accuracy.

### Personal voice profile (optional)

The skill can use the project owner's own enrolled ElevenLabs voice for all generated
narration and dialogue. Install `requirements-voice.txt`, set `ELEVENLABS_API_KEY`,
then enroll a clean recording of your own voice:

```bash
python voice/voice_profile.py enroll path/to/my_voice_sample.mp3 --name "My Bengali Voice" --confirm-own-voice
python story.py script.txt output.mp4 --voice
```

When enrolled, `--voice` uses the saved personal voice ID automatically. Explicit
recorded voice files in the script still take precedence. Without a personal profile,
the existing built-in Bangla voices remain the fallback. The profile is stored outside
the repository in the user's home directory; neither voice samples nor API keys belong
in Git. Enrollment uploads the sample and synthesis sends script text to ElevenLabs,
so internet access, account eligibility, and applicable provider terms are required.
See `docs/PERSONAL_VOICE_PROFILE.md` for setup, status and removal commands.


### Character-wise personal voice assignment

In the Studio's **চরিত্র অনুযায়ী ভয়েস নির্ধারণ** section, assign a saved personal
voice to the exact character name declared in the script cast. Use the reserved
speaker name `narrator` to set a separate narration voice. Render with
`python story.py script.txt output.mp4 --voice`; each unrecorded line is routed
to its assigned voice, while unassigned speakers use the active profile. If no
personal profile is available, the existing built-in Bangla voice fallback is
used. Explicit recorded voice files still take precedence.

Assignments are private local settings in
`~/.2d_animation_voice/speaker_assignments.json`, not repository content.

### Emotion-aware voice acting

With `--voice`, explicit or confidently inferred dialogue emotion is passed to speech
synthesis. Eleven v3 receives an emotion tag; the Edge-TTS fallback uses conservative
rate/pitch changes. Narration and ambiguous lines stay neutral. This is not yet
word-level prosody or pause alignment; listen to the generated audio before delivery.


### Advanced voice performance markup (NG-6)

Dialogue and narration may include optional inline delivery markers:

- `[[pause:short]]` — short dramatic pause.
- `[[pause:long]]` — longer pause.
- `[[emphasis]]শব্দ বা বাক্যাংশ[[/emphasis]]` — emphasize the enclosed phrase.

Eleven v3 receives its supported pause/emphasis audio tags. Other ElevenLabs models
remove unsupported markers while preserving the spoken words. Edge-TTS approximates
pauses with punctuation and emphasis with capitalization; this is not measured timing
or guaranteed expressive control. Keep markers balanced and review the rendered audio.


### Audio quality and synchronization QA (NG-7)

Run `python qa/audio_qa.py output.mp4` to report integrated loudness (LUFS), loudness range,
true/sample peaks, RMS level and silence intervals. Warnings identify levels that need
listening review; the tool never changes the audio. Run `python qa/media_qa.py output.mp4
--require-audio` alongside it to check audio/video stream presence, start offset,
duration difference and full-file decoding. These checks do not claim perceptual
mix quality or phoneme-accurate lip-sync; review the rendered result by listening.
See `docs/development/NG7_AUDIO_QA.md`.

### NG-8 render performance and failure-safe recovery

The renderer selects process workers using CPU availability and a bounded RGBA
frame-buffer memory budget. `RENDER_WORKERS=1` disables multiprocessing;
`RENDER_WORKERS=4` requests up to four workers; and
`RENDER_MEMORY_BUDGET_MB=512` sets the memory budget (default is conservative
and capped at 512 MB). High-resolution frames may reduce the selected worker count.

The final MP4 is encoded and muxed to temporary files in the destination directory.
Only a completed output replaces the requested destination, so a failed render does
not destroy an earlier completed video. Temporary files are cleaned after failure.

Benchmark CPU frame drawing at landscape HD and Full HD sizes:

```bash
python scripts/render_benchmark.py --resolutions 1280x720,1920x1080 --seconds 2 --fps 24
```

The benchmark reports rendered FPS, selected workers and estimated in-flight frame
memory. It excludes FFmpeg encoding and audio muxing. Failure-safe finalization is
not frame-level resume; interrupted renders must currently be restarted. Run the
full 1-minute and 5-minute E2E tests and perform a real Windows hardware benchmark
before accepting performance claims.
See `docs/development/NG8_RENDER_PERFORMANCE_RECOVERY.md`.

### NG-9 frame-level checkpoint recovery

For long renders that must resume after interruption, use:

```bash
python scripts/render_checkpoint.py project.json output.mp4
```

The renderer stores each completed lossless frame and an atomic manifest in
`output.checkpoint/`. Rerun the same command after interruption to reuse verified
frames. The checkpoint fingerprint includes project settings and referenced asset
content; changed inputs require `--reset`. Use `--checkpoint-dir PATH` to choose
another location. Checkpoint PNGs require substantial disk space at high resolutions.
The final MP4 is assembled and audio muxed only after all frames are available.
See `docs/development/NG9_FRAME_CHECKPOINT_RECOVERY.md`.

### NG-10 integrated resumable render and interruption recovery

For a resumable production render, use the checkpoint renderer rather than the
standard non-resumable `render.py` command:

```bash
python scripts/render_checkpoint.py project.json output.mp4
```

If interrupted, rerun the same command to reuse completed frames. The E2E
workflow now runs a simulated mid-render interruption/resume integration test
alongside the 1-minute and 5-minute render checks. See
`docs/development/NG10_RESUMABLE_RENDER_INTEGRATION.md`.




### NG-11 real FFmpeg recovery and Windows validation

Run the real-encoder recovery test with FFmpeg and ffprobe installed:

```bash
pytest -q tests/test_render_checkpoint_ffmpeg.py
```

It simulates a process interruption after persisted frames, preserves an existing
completed output, resumes from the checkpoint, creates an actual H.264 MP4 with
FFmpeg, and runs full media decode QA. This is process interruption testing, not
physical power-loss validation.

Measure the complete checkpoint render, FFmpeg encode, and decode path on the target
computer:

```powershell
python scripts/render_recovery_benchmark.py project.json output.mp4 --report artifacts/windows-render-report.json
```

The report records platform, CPU count, Python/FFmpeg versions, elapsed time,
end-to-end FPS, output/checkpoint sizes, resume cursor, and media QA. Follow
`docs/development/NG11_REAL_FFMPEG_WINDOWS_VALIDATION.md` for the Windows interruption checklist
and the required hardware details. CI does not replace a real Windows hardware test.


## Windows Animation Studio project files and scene timeline

The Streamlit studio editor includes a scene-level timeline and portable project save/open controls.

- Use **প্রজেক্ট সেভ করুন (.json)** to export the current scene configuration in UTF-8 JSON.
- Use **আগের প্রজেক্ট খুলুন** to reopen a saved Studio project.
- The project container records its format identifier and schema version; unsupported versions and invalid dimensions, frame rates, scene counts, or durations are rejected.
- The timeline shows each scene's cumulative start/end time and duration.

Project files currently preserve scene configuration, not uploaded audio/font/image binaries. Keep referenced media available separately. A later asset-management increment will package and relink media. The current timeline is a scene overview, not yet a drag-and-drop multi-track/keyframe editor.


## NG-13 project asset management and media relinking

The Studio's **মিডিয়া ও অ্যাসেট** panel audits local audio, music, font and scene image references. If a JSON project was moved to another computer and media paths are missing, select the replacement file for each missing reference and choose **মিডিয়া রিলিংক করুন**. When all local files are available, export **সম্পূর্ণ প্রজেক্ট + মিডিয়া ডাউনলোড (.zip)**. Open the ZIP on another computer to restore the project and its media together. JSON-only export remains available when media is managed separately.

The portable ZIP stores `project.json`, a SHA-256 `asset_manifest.json`, and deduplicated files under `assets/`. Import rejects path traversal, unexpected paths, excessive archive sizes/counts and checksum mismatches. Remote HTTP(S), data and blob URLs remain external; they are not downloaded. Bundle limits are 512 MB total, 200 MB per asset and 500 assets. This is a local portable bundle, not cloud sync or a persistent media library. See `docs/development/NG13_ASSET_MANAGEMENT.md`.


## NG-14 multi-track timeline editor

The Studio timeline presents Video, Character, Dialogue, Voice, Music and SFX tracks on one cumulative project-time axis. Dialogue and SFX clips can be selected and moved or trimmed using absolute seconds; edits are converted back to scene-local timestamps and constrained to the owning scene. Video, character, voice and music tracks are currently read-only. See `docs/development/NG14_MULTITRACK_TIMELINE.md` for supported operations and limitations.


## NG-15 interactive timeline controls

The Studio shows synchronized visual lanes for Video, Character, Dialogue, Voice, Music and SFX. Dialogue and SFX support move/trim, split, duplicate and delete operations; clip edits are restricted to the owning scene. Voice and Music have independent linear gain controls. FFmpeg-generated RMS samples provide a compact waveform preview when the media can be decoded. The timeline currently uses Streamlit controls and visual clip bars, not pointer-driven drag-and-drop. See `docs/development/NG15_INTERACTIVE_TIMELINE.md`.
