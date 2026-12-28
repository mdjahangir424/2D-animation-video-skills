# Personal voice profile

The skill can use a clone of the project owner's own voice for generated narration
and dialogue. Built-in Bangla Edge-TTS voices remain the fallback until a personal
profile is enrolled.

## Enroll your own voice

1. Install dependencies: `python -m pip install -r requirements-voice.txt`.
2. Set `ELEVENLABS_API_KEY` locally. Never commit this key.
3. Choose a clean recording of your own voice (one speaker, quiet room, no music).
4. Run:

```bash
python voice/voice_profile.py enroll path/to/my_voice_sample.mp3 --name "My Bengali Voice" --confirm-own-voice
```

The sample is uploaded to ElevenLabs to create an Instant Voice Clone. The local
profile stores only the provider voice ID and settings, not the sample or API key.
Check current account eligibility, usage limits, pricing, privacy and cloning terms.

## Generate stories in your voice

```bash
python story.py script.txt output.mp4 --voice
```

When a personal profile exists, `--voice` uses it for all unrecorded narration
and dialogue. Explicit `{voice/file.wav}` recordings still take precedence.
Without a profile, the existing built-in Bangla voices are used.

Check or remove the local profile:

```bash
python voice/voice_profile.py status
python voice/voice_profile.py remove
```

The profile is stored outside the repository at
`~/.2d_animation_voice/profile.json`; override with `ANIMATION_VOICE_PROFILE`.
Keep samples and credentials private; do not commit them. Enrollment and synthesis
need internet and send the sample/text to ElevenLabs. This feature is not offline.


## Multiple voice profiles

The Studio can keep multiple locally registered voice IDs. Enrolling another voice
adds it to the local registry and makes it active. Use the **সংরক্ষিত ভয়েস প্রোফাইল**
selector in the Studio to switch the active voice. Removing a profile removes only
the local reference; it does not delete a cloned voice from the ElevenLabs account.
The original single-profile file is migrated into the registry when the registry is
first read. API keys and uploaded recordings are not stored in the registry.


## Character-wise voice assignment

The local Studio voice settings can assign a saved profile to each exact character
name used in the story cast, and can assign a separate profile to the reserved
speaker ID `narrator`. For example, assign `রাহিম` to one voice, `মা` to another,
and `narrator` to a third. When rendering with `--voice`, each unrecorded line
uses its speaker's assigned profile. Lines without an explicit assignment use
the currently active profile; if no personal profile exists, the built-in
Bangla voice fallback is retained. Explicit `{voice/file.wav}` recordings
continue to take precedence.

Assignments are stored locally in
`~/.2d_animation_voice/speaker_assignments.json` (or beside the overridden
profile path). The file contains speaker IDs and local provider voice IDs only;
it does not contain API keys or audio samples. Removing a profile also clears
assignments that refer to it. Use the Studio's **চরিত্র অনুযায়ী ভয়েস নির্ধারণ**
section to save or clear an assignment by selecting the active default voice.

## Emotion-aware voice acting

When generating dialogue with `--voice`, the story compiler passes the same explicit
or conservatively inferred emotion used by the acting planner into speech synthesis.
The optional `voice_acting.py` mapping keeps narration neutral and maps supported
character emotions (happy, sad, angry, surprised) to deterministic delivery cues.
Eleven v3 receives an emotion audio tag; other ElevenLabs models receive the original
text unchanged. The Edge-TTS fallback uses bounded rate/pitch adjustments. Unknown
or ambiguous emotions remain neutral.

This is a first deterministic delivery layer: it does not yet provide phoneme-level
prosody control, word-level emphasis, measured pauses, or guarantee that every voice
model will render an emotion identically. Review generated audio before publishing.


## Advanced dialogue delivery controls (NG-6)

Add optional markers directly to Bengali dialogue text:

```text
রাহিম (happy): দাঁড়াও [[pause:short]] একটা কথা বলি!
মা: [[emphasis]]সাবধানে[[/emphasis]] যেও।
```

- `[[pause:short]]` and `[[pause:long]]` request a pause.
- `[[emphasis]]...[[/emphasis]]` marks a phrase for emphasis.

Eleven v3 receives pause and strong-emphasis audio tags. Other ElevenLabs models
strip unsupported controls while retaining the words. Edge-TTS uses punctuation
and capitalization as an approximation. Provider behavior varies; inspect the
generated narration before publishing. This layer does not claim phoneme-level
prosody or acoustically measured pause duration.
