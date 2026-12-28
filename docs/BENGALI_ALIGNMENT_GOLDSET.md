# Bengali alignment gold-set manifest

Each recording directory contains a manifest and its local audio file. Keep private recordings out of Git unless redistribution is explicitly authorized.

## Required metadata

The manifest must include:
- dataset_id
- license: name, permission_basis (open_license, written_permission, or public_domain), attribution
- privacy: consent_status=granted, pii_reviewed=true, permitted_uses includes alignment_evaluation
- transcript: language=bn, manually verified text
- annotation: approved status, distinct annotator and reviewer IDs, timezone-aware ISO-8601 reviewed_at
- recording: relative audio_file path, SHA-256, duration_seconds, sample_rate_hz, channels
- reference: non-empty words and phonemes arrays with stable IDs, labels, start/end seconds and speaker_id; each phoneme also has word_id

## Validation rules

- Only use recordings with documented permission and explicit evaluation consent.
- Word and phoneme times must be valid, sorted, and within the audio duration.
- Every phoneme must reference a valid word and match that word's speaker_id.
- The validator rejects audio paths escaping the dataset directory and verifies the local file's SHA-256.
- Audio is read locally for checksum verification only; it is not uploaded or transmitted.
- PASS means metadata and structural checks passed, not that human phonetic labels or boundaries are linguistically correct. Independent review remains mandatory.

Run: python voice/alignment_goldset.py path/to/manifest.json -o validation.json
