## NG-7 audio quality diagnostics

Run `python qa/audio_qa.py output.mp4` (or point it at a WAV/MP3 file) to
measure integrated loudness (LUFS), loudness range, true peak, sample peak,
RMS level, and detected silence intervals. The report is JSON and does not
modify the source media. Defaults use a -45 dB silence threshold, 0.5-second
minimum silence interval, and -1 dBFS true-peak ceiling; thresholds can be
adjusted on the command line. Loudness, peak, and silence findings are
warnings for review, while missing/invalid audio and FFmpeg analysis failures
fail the audit. These measurements are objective diagnostics, not a
substitute for listening to dialogue intelligibility, music balance, or
character-specific lip-sync. Existing `media_qa.py` remains responsible for
video/audio stream presence, start offset, duration delta, and full decode QA.
