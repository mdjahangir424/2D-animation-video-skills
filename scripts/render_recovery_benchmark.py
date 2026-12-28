#!/usr/bin/env python3
"""Measure a complete checkpoint render, FFmpeg encode, and media decode audit."""
from __future__ import annotations

import argparse
import json
import os
import platform
import shutil
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
import _paths  # noqa: E402,F401

from media_qa import audit_media
from scripts.render_checkpoint import render_resumable


def _version(command: str) -> str | None:
    executable = shutil.which(command)
    if not executable:
        return None
    result = subprocess.run(
        [executable, "-version"], capture_output=True, text=True, check=False
    )
    return (result.stdout or result.stderr).splitlines()[0] if result.returncode == 0 else None


def _tree_size(directory: Path) -> int:
    return sum(path.stat().st_size for path in directory.rglob("*") if path.is_file())


def benchmark(project: Path, output: Path, checkpoint_dir: Path | None = None) -> dict:
    if not shutil.which("ffmpeg") or not shutil.which("ffprobe"):
        raise RuntimeError("FFmpeg and ffprobe must be available on PATH.")
    started = time.perf_counter()
    render_report = render_resumable(
        str(project), str(output), str(checkpoint_dir) if checkpoint_dir else None
    )
    elapsed = time.perf_counter() - started
    qa = audit_media(output)
    directory = checkpoint_dir or output.with_name(output.stem + ".checkpoint")
    total_frames = int(render_report["frames"])
    return {
        "result": "PASS" if qa["passed"] else "FAIL",
        "benchmark_type": "end-to-end checkpoint render + real FFmpeg encode + full media decode",
        "platform": platform.platform(),
        "python": platform.python_version(),
        "cpu_count": os.cpu_count(),
        "ffmpeg": _version("ffmpeg"),
        "ffprobe": _version("ffprobe"),
        "project": str(project),
        "output": str(output),
        "output_bytes": output.stat().st_size if output.exists() else 0,
        "checkpoint_bytes": _tree_size(directory) if directory.exists() else 0,
        "frames": total_frames,
        "resumed_from_frame": render_report["resumed_from_frame"],
        "elapsed_seconds": round(elapsed, 3),
        "end_to_end_fps": round(total_frames / elapsed, 2) if elapsed else None,
        "media_qa": qa,
    }


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("project", type=Path, help="Scene JSON project")
    parser.add_argument("output", type=Path, help="Destination MP4")
    parser.add_argument("--checkpoint-dir", type=Path, help="Optional checkpoint directory")
    parser.add_argument("--report", type=Path, help="Optional JSON report path")
    args = parser.parse_args(argv)
    try:
        report = benchmark(args.project, args.output, args.checkpoint_dir)
    except (OSError, ValueError, RuntimeError) as exc:
        parser.error(str(exc))
    payload = json.dumps(report, ensure_ascii=False, indent=2)
    print(payload)
    if args.report:
        args.report.parent.mkdir(parents=True, exist_ok=True)
        args.report.write_text(payload + "\n", encoding="utf-8")
    return 0 if report["result"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
