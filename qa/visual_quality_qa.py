"""Sample rendered video frames and report conservative visual-quality diagnostics."""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import _paths  # noqa: E402,F401  (adds the project folders)

import argparse
import hashlib
import json
import subprocess
import tempfile
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont, ImageStat


def _sample_frames(video_path: Path, sample_interval: float, width: int):
    with tempfile.TemporaryDirectory(prefix="ng31-visual-qa-") as temp_dir:
        pattern = Path(temp_dir) / "frame-%06d.png"
        subprocess.run(
            [
                "ffmpeg", "-hide_banner", "-loglevel", "error", "-i", str(video_path),
                "-vf", f"fps={1.0 / sample_interval},scale={width}:-1:flags=area",
                "-vsync", "0", str(pattern),
            ],
            capture_output=True, text=True, check=True,
        )
        frames = []
        for index, path in enumerate(sorted(Path(temp_dir).glob("frame-*.png"))):
            with Image.open(path) as image:
                rgb = image.convert("RGB")
                gray = rgb.convert("L")
                stats = ImageStat.Stat(gray)
                frames.append({
                    "sample_index": index,
                    "timestamp_seconds": round(index * sample_interval, 3),
                    "image": rgb.copy(),
                    "mean_luma": round(stats.mean[0], 3),
                    "luma_stddev": round(stats.stddev[0], 3),
                    "sha256": hashlib.sha256(gray.tobytes()).hexdigest(),
                })
        return frames


def build_visual_contact_sheet(frames, output_path, *, columns=4, cell_width=320):
    """Write a labeled contact sheet from sampled frames."""
    if not frames:
        raise ValueError("At least one sampled frame is required.")
    output = Path(output_path)
    thumb_height = max(1, round(frames[0]["image"].height * cell_width / frames[0]["image"].width))
    label_height = 28
    rows = (len(frames) + columns - 1) // columns
    sheet = Image.new("RGB", (columns * cell_width, rows * (thumb_height + label_height)), "#E9EDF2")
    draw = ImageDraw.Draw(sheet)
    font = ImageFont.load_default()
    for index, frame in enumerate(frames):
        x = (index % columns) * cell_width
        y = (index // columns) * (thumb_height + label_height)
        thumb = frame["image"].resize((cell_width, thumb_height), Image.Resampling.LANCZOS)
        sheet.paste(thumb, (x, y))
        draw.text((x + 8, y + thumb_height + 7),
                  f'{frame["timestamp_seconds"]:.1f}s | Luma {frame["mean_luma"]:.1f}',
                  fill="#172033", font=font)
    output.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(output, format="PNG", optimize=True)
    return output


def audit_visual_quality(video_path, *, sample_interval=1.0, black_luma_threshold=8.0,
                         black_stddev_threshold=6.0, frozen_diff_threshold=0.5,
                         frozen_run_threshold=3, frame_width=320, contact_sheet=None):
    """Return sampled-frame diagnostics; never modifies the source video."""
    media = Path(video_path)
    report = {
        "file": str(media), "passed": False, "errors": [], "warnings": [],
        "sample_interval_seconds": sample_interval, "sampled_frame_count": 0,
        "black_frame_samples": [], "frozen_runs": [], "frames": [],
        "contact_sheet": None,
    }
    if sample_interval <= 0 or frame_width < 16 or frozen_run_threshold < 2:
        report["errors"].append("Invalid visual QA sampling configuration.")
        return report
    if not media.is_file():
        report["errors"].append("Video file does not exist.")
        return report
    try:
        frames = _sample_frames(media, sample_interval, frame_width)
    except (OSError, subprocess.CalledProcessError) as exc:
        detail = getattr(exc, "stderr", "") or str(exc)
        report["errors"].append(f"FFmpeg frame sampling failed: {detail.strip()}")
        return report
    if not frames:
        report["errors"].append("No video frames could be sampled.")
        return report

    report["sampled_frame_count"] = len(frames)
    for frame in frames:
        report["frames"].append({
            key: frame[key] for key in ("sample_index", "timestamp_seconds", "mean_luma", "luma_stddev")
        })
        if frame["mean_luma"] <= black_luma_threshold and frame["luma_stddev"] <= black_stddev_threshold:
            report["black_frame_samples"].append(frame["timestamp_seconds"])

    run_start = None
    run_length = 0
    previous = None
    for frame in frames:
        is_frozen = previous is not None and frame["sha256"] == previous["sha256"]
        if is_frozen:
            if run_start is None:
                run_start = previous["timestamp_seconds"]
                run_length = 2
            else:
                run_length += 1
        else:
            if run_length >= frozen_run_threshold:
                report["frozen_runs"].append({
                    "start_seconds": run_start,
                    "end_seconds": previous["timestamp_seconds"],
                    "sample_count": run_length,
                })
            run_start, run_length = None, 0
        previous = frame
    if run_length >= frozen_run_threshold:
        report["frozen_runs"].append({
            "start_seconds": run_start,
            "end_seconds": previous["timestamp_seconds"],
            "sample_count": run_length,
        })

    if report["black_frame_samples"]:
        report["warnings"].append("Near-black sampled frames detected; verify intentional fades and scene transitions.")
    if report["frozen_runs"]:
        report["warnings"].append("Repeated identical sampled frames detected; verify intentional static shots.")
    if contact_sheet:
        try:
            report["contact_sheet"] = str(build_visual_contact_sheet(frames, contact_sheet))
        except (OSError, ValueError) as exc:
            report["errors"].append(f"Could not create visual contact sheet: {exc}")
    report["passed"] = not report["errors"]
    return report


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("video", help="Rendered video path")
    parser.add_argument("--sample-interval", type=float, default=1.0)
    parser.add_argument("--contact-sheet", help="Optional PNG contact-sheet output path")
    args = parser.parse_args(argv)
    report = audit_visual_quality(
        args.video, sample_interval=args.sample_interval, contact_sheet=args.contact_sheet
    )
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0 if report["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
