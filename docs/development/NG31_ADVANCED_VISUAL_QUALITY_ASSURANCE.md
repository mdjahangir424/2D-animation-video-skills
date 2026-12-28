# NG-31 — Advanced Frame-Level Visual Quality Assurance

## Included
- Sample frames from rendered MP4 files at a configurable interval using FFmpeg.
- Measure sampled-frame luminance and contrast statistics.
- Flag near-black samples and repeated identical samples as review warnings, not automatic failures, because intentional fades and static shots are valid creative choices.
- Generate a timestamped visual contact sheet for human review.
- Attach structured visual QA metrics and the contact sheet to the 1-minute and 5-minute end-to-end render artifacts.

## Validation
Unit tests cover normal moving footage, black frames, repeated static frames, missing files, invalid sampling configuration, and contact-sheet generation. The end-to-end workflow runs the visual audit against both complete story renders.

## Limitations
This is sampled-frame structural QA, not semantic image understanding. It does not verify character anatomy, story continuity from pixels, caption OCR/safe areas, or perceptual motion quality. Warnings require human review; CI success is not visual sign-off.
