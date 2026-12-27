# NG-10 — Integrated resumable render workflow

## Supported command

Use the checkpoint renderer as the resumable render entry point:

```bash
python scripts/render_checkpoint.py project.json output.mp4
```

If rendering is interrupted, run the exact same command again. Completed PNG
frames are reused; only the missing suffix is rendered. Use `--reset` only
when intentionally discarding the saved work.

## Interruption/resume verification

Run the focused integration test:

```bash
pytest -q tests/test_render_checkpoint.py tests/test_render_checkpoint_resume.py
```

The integration test renders a two-scene project, injects a failure after
three completed frames, reruns the same project, and verifies that only the
remaining frame is rendered before the final output is atomically published.
The test uses a deterministic encoder stand-in; it validates frame generation,
checkpoint recovery, scene-boundary state restoration, and output publication,
but it does not benchmark FFmpeg encoding or simulate a physical Windows power
failure.

## Operational limits

- Keep the checkpoint directory intact and ensure sufficient disk space.
- The final FFmpeg encoding/audio mux stage restarts after interruption; cached
  frames are reused.
- The regular `python render.py project.json output.mp4` command remains the
  non-resumable fast path.
- Perform a real Windows PC interruption/resume and media playback check before
  production use.
