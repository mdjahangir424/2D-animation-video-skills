# NG-8 — Render performance and failure-safe output

## Memory-aware parallel rendering

The renderer now limits process workers using both CPU availability and an estimated
RGBA frame-buffer budget. The estimate reserves four full frames per worker to cover
the worker frame and the parent's bounded result queue. This prevents high-resolution
renders from blindly starting the same number of processes as a small preview.

- `RENDER_WORKERS=1` disables multiprocessing.
- `RENDER_WORKERS=4` requests up to four workers; the memory cap can lower this.
- `RENDER_MEMORY_BUDGET_MB=512` sets the frame-buffer budget. The default is a
  conservative fraction of available memory, capped at 512 MB.
- The renderer still uses a bounded queue; it does not enqueue every frame of a long film.

## Failure-safe finalization

Video is encoded to a unique temporary file in the destination directory. When audio
is present, the muxed output is also written to a temporary file. Only after all
rendering and muxing steps succeed is the completed file atomically moved over the
requested destination. A failed render therefore leaves any previous completed
output untouched and cleans up its temporary files.

This is safe finalization, not frame-level checkpoint resume: an interrupted render
must be started again. Scene/frame checkpointing is a separate future improvement.

## Performance benchmark

Run a CPU frame-render benchmark at the target output sizes:

```bash
python scripts/render_benchmark.py --resolutions 1280x720,1920x1080 --seconds 2 --fps 24
```

Use `--workers 1` to compare serial rendering or `--output artifacts/render-benchmark.json`
to save the report. The report records rendered FPS, selected workers and estimated
in-flight frame-buffer memory. It measures frame drawing only; FFmpeg encoding,
audio synthesis/muxing, storage speed and end-to-end wall-clock time are excluded.

## Validation

```bash
pytest -q tests/test_render_recovery.py
python scripts/render_benchmark.py --resolutions 320x180 --seconds 1 --fps 4
python scripts/render_duration_e2e.py --duration 60
python scripts/render_duration_e2e.py --duration 300
```

The existing 1-minute/5-minute E2E jobs remain the full MP4 and decode gates. A
separate real 720p/1080p benchmark on representative Windows hardware is still
required before claiming a performance improvement on the user's PC.
