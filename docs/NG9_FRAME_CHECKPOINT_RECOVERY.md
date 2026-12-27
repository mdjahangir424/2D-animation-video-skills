# NG-9 — Frame-level checkpoint recovery

## Resume interrupted renders

Use the checkpoint renderer instead of the standard renderer when a long render must
survive interruption:

```bash
python scripts/render_checkpoint.py project.json output.mp4
```

The default checkpoint folder is `output.checkpoint/`. Each completed frame is stored
as a lossless PNG, then the manifest is atomically advanced. If the process or machine
stops, rerun the same command; already completed frames are reused and rendering
continues from the next verified frame. The final MP4 is assembled only after every
frame exists, then audio is muxed and the destination is replaced atomically.

A checkpoint is bound to a fingerprint of the normalized project configuration and
the content of referenced audio, music, font and image assets. If any input changes,
the renderer refuses to mix old and new frames. Use `--reset` to discard the
checkpoint and start from frame zero:

```bash
python scripts/render_checkpoint.py project.json output.mp4 --reset
```

You can move the checkpoint folder with `--checkpoint-dir PATH`, but keep it intact
between runs. Checkpoint PNGs consume disk space approximately proportional to the
uncompressed frame count and resolution. Keep enough free disk space; do not store
private voice recordings or source assets inside the repository.

## Guarantees and limits

- Completed frame files are lossless and individually committed before the manifest
  advances. A missing final frame causes the manifest cursor to roll back safely.
- Project/asset fingerprint mismatch is a hard stop; stale frames are never silently reused.
- The final output remains untouched until encoding and optional audio mux both succeed.
- Checkpointing is per frame, not per scene. A crash may lose only the currently
  writing frame; earlier frames are reused.
- This first version uses PNG files on disk and may need substantial storage for
  1080p or long-form video. It does not checkpoint FFmpeg's internal encoder state.
- Scene transitions and audio are applied in the final frame sequence; the checkpoint
  directory is retained after success so the same project can be reassembled.
- Run the standard 1-minute and 5-minute end-to-end render gates, plus checkpoint
  interruption/resume tests, before relying on it for production work.
