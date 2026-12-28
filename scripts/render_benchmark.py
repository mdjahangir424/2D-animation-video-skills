#!/usr/bin/env python3
"""Measure frame-render throughput and memory-aware worker selection."""
from __future__ import annotations

import argparse
import json
import os
import time
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
import _paths  # noqa: E402,F401

import render


def benchmark(width: int, height: int, seconds: float, fps: int) -> dict:
    if width < 16 or height < 16 or seconds <= 0 or not 1 <= fps <= 60:
        raise ValueError("Use dimensions >=16, positive seconds and fps 1-60.")
    scene = {
        "duration": seconds,
        "background": {"type": "gradient", "top": "#263B59", "bottom": "#7896A8"},
        "objects": [
            {"type": "person", "name": "Rahim", "preset": "man",
             "x": width * 0.5, "y": height * 0.88, "size": height * 0.55,
             "expression": "happy", "arm_pose": "explain", "walk": True},
            {"type": "text", "text": "বাংলার গল্প", "x": width * 0.5,
             "y": height * 0.12, "size": max(18, int(height * 0.055)),
             "color": "#FFFFFF"},
        ],
    }
    cfg = {"width": width, "height": height, "fps": fps, "scenes": [scene]}
    render.validate(cfg)
    total = int(seconds * fps)
    workers = render.worker_count(total, (width, height))
    jobs = ((0, index / fps, 0.0) for index in range(total))
    started = time.perf_counter()
    rendered = 0
    for _frame in render.rendered_frames(cfg, (width, height), jobs, workers):
        rendered += 1
    elapsed = time.perf_counter() - started
    frame_bytes = width * height * 4
    return {
        "resolution": f"{width}x{height}",
        "fps_target": fps,
        "frames_rendered": rendered,
        "elapsed_seconds": round(elapsed, 3),
        "rendered_fps": round(rendered / elapsed, 2) if elapsed else None,
        "workers_selected": workers,
        "estimated_inflight_frame_buffers_mb": round(workers * 4 * frame_bytes / 1048576, 1),
    }


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--resolutions", default="1280x720,1920x1080",
                        help="Comma-separated WIDTHxHEIGHT values")
    parser.add_argument("--seconds", type=float, default=2.0)
    parser.add_argument("--fps", type=int, default=24)
    parser.add_argument("--workers", type=int,
                        help="Preferred worker count; still limited by memory budget")
    parser.add_argument("--output", type=Path, help="Optional JSON report path")
    args = parser.parse_args(argv)
    if args.workers is not None:
        if args.workers < 1:
            parser.error("--workers must be positive")
        os.environ["RENDER_WORKERS"] = str(args.workers)
    resolutions = []
    try:
        for item in args.resolutions.split(","):
            width, height = (int(part) for part in item.lower().split("x", 1))
            resolutions.append((width, height))
        report = {
            "result": "PASS",
            "benchmark_type": "CPU frame rendering; excludes FFmpeg encoding and audio mux",
            "results": [benchmark(w, h, args.seconds, args.fps) for w, h in resolutions],
        }
    except (ValueError, RuntimeError) as exc:
        parser.error(str(exc))
    payload = json.dumps(report, ensure_ascii=False, indent=2)
    print(payload)
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(payload + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
