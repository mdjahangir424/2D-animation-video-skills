# NG-11 — Real FFmpeg recovery and Windows validation

## Real encoder recovery test

Run the actual-encoder integration test (FFmpeg and ffprobe must be installed):

```bash
pytest -q tests/test_render_checkpoint_ffmpeg.py
```

The test injects a process interruption after five persisted frames, confirms that
an existing completed destination is not overwritten, resumes the same project,
runs the real FFmpeg H.264 encoder, and decodes/probes the resulting MP4 with
`media_qa.py`. It verifies the output dimensions, checkpoint cursor, and complete
manifest. This is a controlled process-level interruption, not a physical power cut.

## End-to-end hardware benchmark

Use a representative project and keep the output/checkpoint on the same target disk:

```powershell
python scripts/render_recovery_benchmark.py project.json output.mp4 --report artifacts/windows-render-report.json
```

The JSON report records OS, Python, CPU count, FFmpeg versions, elapsed wall time,
end-to-end frames per second, output size, checkpoint disk usage, resume cursor,
and full media decode QA. Run once from a clean checkpoint, then repeat on the
same project to measure the cached-frame encode path. Do not compare runs with
different projects, resolutions, frame rates, worker settings, or storage devices.

For a reproducible comparison, record:
- CPU model and physical/logical core count from Windows Task Manager or System Information.
- Installed RAM and free disk space before the run.
- Project resolution, FPS, duration, worker and memory-budget environment variables.
- Whether the checkpoint directory was new or reused.
- End-to-end FPS, output bytes, checkpoint bytes, and media QA result.

## Windows interruption/resume checklist

1. Install the supported Python dependencies and FFmpeg; verify `ffmpeg -version`
   and `ffprobe -version` work in a new PowerShell window.
2. Start a resumable render using `python scripts/render_checkpoint.py project.json output.mp4`.
3. After several frames have been written, stop the Python process with Ctrl+C or
   Task Manager. Keep the `output.checkpoint` directory.
4. Run the exact same command again. Confirm that the reported
   `resumed_from_frame` is greater than zero and that the output MP4 is created.
5. Run `python qa/media_qa.py output.mp4` and play the MP4 from beginning to end.
6. Run the benchmark command and save the JSON report with the hardware details.

A Ctrl+C/Task Manager stop validates process interruption only. A real power-loss
test must be performed separately on a non-critical machine with a backed-up project
and stable power/UPS; do not deliberately cut power on a machine with unsaved work.
No physical Windows test is claimed until a report from that machine is reviewed.

## Known limits

- The test validates FFmpeg final encoding after frame recovery; it does not resume
  FFmpeg halfway through encoding. If encoding is interrupted, encoding restarts
  from the cached PNG frames.
- A real Windows hardware result depends on the user's CPU, RAM, disk and FFmpeg
  build. CI success is not a substitute for a Windows benchmark.
- Checkpoint PNGs can consume substantial storage at 720p/1080p.
