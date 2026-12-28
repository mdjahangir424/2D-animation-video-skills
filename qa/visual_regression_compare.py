"""Compare rendered videos against a reference render to detect visual regressions."""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import _paths  # noqa: E402,F401  (adds the project folders)

import argparse
import json
import subprocess
import tempfile
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw, ImageFont, ImageStat


def _extract_frames(video_path: Path, interval: float, width: int):
    with tempfile.TemporaryDirectory(prefix="ng32-regression-") as directory:
        pattern = Path(directory) / "frame-%06d.png"
        subprocess.run(
            [
                "ffmpeg", "-hide_banner", "-loglevel", "error", "-i", str(video_path),
                "-vf", f"fps={1.0 / interval},scale={width}:-1:flags=area",
                "-vsync", "0", str(pattern),
            ],
            capture_output=True, text=True, check=True,
        )
        frames = []
        for index, path in enumerate(sorted(Path(directory).glob("frame-*.png"))):
            with Image.open(path) as image:
                frames.append(image.convert("RGB").copy())
        return frames


def _frame_difference(reference: Image.Image, candidate: Image.Image, pixel_threshold: int):
    if reference.size != candidate.size:
        raise ValueError("Sampled frame dimensions differ.")
    diff = ImageChops.difference(reference, candidate).convert("L")
    stats = ImageStat.Stat(diff)
    histogram = diff.histogram()
    changed = sum(histogram[pixel_threshold + 1:])
    pixels = reference.width * reference.height
    return {
        "mean_absolute_error": round(stats.mean[0], 4),
        "changed_pixel_ratio": round(changed / pixels, 6),
    }


def build_regression_contact_sheet(pairs, output_path, *, columns=2, cell_width=320):
    """Write reference/candidate pairs and their difference images for review."""
    if not pairs:
        raise ValueError("At least one frame pair is required.")
    thumb_height = max(1, round(pairs[0][0].height * cell_width / pairs[0][0].width))
    label_height = 24
    rows = (len(pairs) + columns - 1) // columns
    sheet = Image.new("RGB", (columns * cell_width * 2, rows * (thumb_height + label_height)), "#E9EDF2")
    draw = ImageDraw.Draw(sheet)
    font = ImageFont.load_default()
    for index, (reference, candidate, timestamp, metrics) in enumerate(pairs):
        x = (index % columns) * cell_width * 2
        y = (index // columns) * (thumb_height + label_height)
        left = reference.resize((cell_width, thumb_height), Image.Resampling.LANCZOS)
        right = candidate.resize((cell_width, thumb_height), Image.Resampling.LANCZOS)
        sheet.paste(left, (x, y))
        sheet.paste(right, (x + cell_width, y))
        draw.text((x + 6, y + thumb_height + 5),
                  f"{timestamp:.1f}s | ref", fill="#172033", font=font)
        draw.text((x + cell_width + 6, y + thumb_height + 5),
                  f"candidate | MAE {metrics['mean_absolute_error']:.2f}",
                  fill="#172033", font=font)
    output = Path(output_path)
    output.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(output, format="PNG", optimize=True)
    return output


def compare_video_regression(reference_video, candidate_video, *, sample_interval=1.0,
                              mean_error_threshold=2.5, changed_pixel_threshold=0.03,
                              pixel_threshold=12, frame_width=320, contact_sheet=None):
    """Compare timestamp-aligned frames; source videos are never modified."""
    reference_path, candidate_path = Path(reference_video), Path(candidate_video)
    report = {
        "passed": False, "errors": [], "warnings": [],
        "reference": str(reference_path), "candidate": str(candidate_path),
        "sample_interval_seconds": sample_interval,
        "thresholds": {
            "mean_absolute_error": mean_error_threshold,
            "changed_pixel_ratio": changed_pixel_threshold,
            "pixel_difference_threshold": pixel_threshold,
        },
        "compared_frame_count": 0, "regressed_frames": [],
        "frames": [], "contact_sheet": None,
    }
    if (sample_interval <= 0 or frame_width < 16 or mean_error_threshold < 0
            or not 0 <= changed_pixel_threshold <= 1 or not 0 <= pixel_threshold <= 254):
        report["errors"].append("Invalid visual regression configuration.")
        return report
    for path, label in ((reference_path, "Reference"), (candidate_path, "Candidate")):
        if not path.is_file():
            report["errors"].append(f"{label} video file does not exist.")
    if report["errors"]:
        return report
    try:
        reference_frames = _extract_frames(reference_path, sample_interval, frame_width)
        candidate_frames = _extract_frames(candidate_path, sample_interval, frame_width)
    except (OSError, subprocess.CalledProcessError) as exc:
        detail = getattr(exc, "stderr", "") or str(exc)
        report["errors"].append(f"FFmpeg frame extraction failed: {detail.strip()}")
        return report
    if not reference_frames or not candidate_frames:
        report["errors"].append("One or both videos produced no sampled frames.")
        return report
    if len(reference_frames) != len(candidate_frames):
        report["errors"].append(
            f"Sample count differs: reference={len(reference_frames)}, candidate={len(candidate_frames)}."
        )
        return report

    pairs = []
    for index, (reference, candidate) in enumerate(zip(reference_frames, candidate_frames)):
        if reference.size != candidate.size:
            report["errors"].append(f"Frame {index} dimensions differ.")
            return report
        metrics = _frame_difference(reference, candidate, pixel_threshold)
        timestamp = round(index * sample_interval, 3)
        regressed = (
            metrics["mean_absolute_error"] > mean_error_threshold
            and metrics["changed_pixel_ratio"] > changed_pixel_threshold
        )
        item = {"sample_index": index, "timestamp_seconds": timestamp, **metrics,
                "regression_detected": regressed}
        report["frames"].append(item)
        if regressed:
            report["regressed_frames"].append(item)
        pairs.append((reference, candidate, timestamp, metrics))

    report["compared_frame_count"] = len(pairs)
    if report["regressed_frames"]:
        report["warnings"].append(
            f"Visual differences exceeded configured thresholds in {len(report['regressed_frames'])} sampled frame(s)."
        )
    if contact_sheet:
        try:
            report["contact_sheet"] = str(build_regression_contact_sheet(pairs, contact_sheet))
        except (OSError, ValueError) as exc:
            report["errors"].append(f"Could not create regression contact sheet: {exc}")
    report["passed"] = not report["errors"] and not report["regressed_frames"]
    return report


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("reference", help="Previously approved reference MP4")
    parser.add_argument("candidate", help="New candidate MP4")
    parser.add_argument("--sample-interval", type=float, default=1.0)
    parser.add_argument("--mean-error-threshold", type=float, default=2.5)
    parser.add_argument("--changed-pixel-threshold", type=float, default=0.03)
    parser.add_argument("--contact-sheet", help="Optional side-by-side PNG report")
    parser.add_argument("--report", help="Optional JSON report path")
    args = parser.parse_args(argv)
    report = compare_video_regression(
        args.reference, args.candidate, sample_interval=args.sample_interval,
        mean_error_threshold=args.mean_error_threshold,
        changed_pixel_threshold=args.changed_pixel_threshold,
        contact_sheet=args.contact_sheet,
    )
    serialized = json.dumps(report, ensure_ascii=False, indent=2)
    print(serialized)
    if args.report:
        output = Path(args.report)
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_text(serialized + "\n", encoding="utf-8")
    return 0 if report["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
