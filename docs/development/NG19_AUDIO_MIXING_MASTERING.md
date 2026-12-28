# NG-19 Professional Audio Mixing & Mastering

The project renderer now supports a configurable final audio master stage. Existing projects remain compatible: when `audio_mastering` is omitted, the defaults are Web Video (-14 LUFS, -2 dBFS true-peak ceiling, master gain 1.0).

## Editor controls

Open **Advanced Multi-track Timeline Studio → NG-19 Professional Audio Mixing & Mastering**.

- Master Volume: global output gain (0–2).
- SFX Bus Volume: global gain applied to the combined sound-effects bus (0–2).
- Mastering Preset: Web Video, Podcast, Cinematic or Broadcast.
- Target Loudness: -24 to -9 LUFS.
- True Peak Ceiling: -9 to -0.1 dBFS.
- Voice Ducking: enable/disable sidechain compression and adjust threshold, ratio, attack and release.

Voice and Music retain their existing per-track gain, trim, fades and automation controls. Individual SFX retain their own gain envelopes; the new SFX bus level is applied after those clips have been combined.

## Project configuration

Optional JSON example:

```json
{
  "audio_mastering": {
    "preset": "web_video",
    "master_volume": 1.0,
    "sfx_bus_volume": 1.0,
    "target_lufs": -14.0,
    "true_peak_dbfs": -2.0,
    "lra": 11.0,
    "ducking_enabled": true,
    "ducking_threshold": 0.03,
    "ducking_ratio": 6.0,
    "ducking_attack_ms": 20,
    "ducking_release_ms": 350
  }
}
```

All numeric settings are validated before render. The final mix uses FFmpeg EBU R128 loudness normalization, a true-peak limiter and 48 kHz resampling. Voice-triggered ducking uses FFmpeg sidechain compression; it is level-following compression, not semantic speech recognition.

## Quality checks

The editor runs the existing `audio_qa.audit_audio` after rendering and displays integrated LUFS, true peak, sample peak, silence/clipping warnings, and a quiet-window RMS background-noise risk estimate. The noise estimate uses the 10th-percentile 250 ms RMS window and a default -45 dBFS review threshold; it is a screening heuristic, not a calibrated noise-floor measurement, and intentional music/ambience may trigger it. The pre-export panel validates settings and reports configured tracks; it does not predict the final loudness. The post-render report measures the actual encoded output.

Automated signal measurements cannot determine subjective balance, dialogue intelligibility, noise character or artistic mastering quality. Listen to the exported MP4 on headphones and speakers before delivery.
