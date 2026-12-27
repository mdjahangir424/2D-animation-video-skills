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
python voice_profile.py enroll path/to/my_voice_sample.mp3 --name "My Bengali Voice" --confirm-own-voice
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
python voice_profile.py status
python voice_profile.py remove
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
