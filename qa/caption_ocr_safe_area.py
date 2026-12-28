"""Optional OCR-based caption visibility and safe-area QA for rendered videos.

Tesseract is an optional system dependency. The audit reports unavailable OCR
capabilities explicitly and never treats missing language data as a successful scan.
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import _paths  # noqa: E402,F401  (adds the project folders)

import argparse
import json
import shutil
import subprocess
import tempfile
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont


def evaluate_caption_boxes(items, frame_width, frame_height, *, safe_margin=0.05,
                           min_confidence=35.0):
    """Evaluate OCR word boxes; boxes use pixel x/y/width/height coordinates."""
    if frame_width <= 0 or frame_height <= 0:
        raise ValueError("Frame dimensions must be positive.")
    if not 0 <= safe_margin < 0.5:
        raise ValueError("safe_margin must be in [0, 0.5).")
    safe = {
        "left": frame_width * safe_margin,
        "top": frame_height * safe_margin,
        "right": frame_width * (1 - safe_margin),
        "bottom": frame_height * (1 - safe_margin),
    }
    words = []
    warnings = []
    for item in items:
        text = str(item.get("text", "")).strip()
        if not text:
            continue
        try:
            confidence = float(item.get("confidence", -1))
            x, y = int(item["x"]), int(item["y"])
            width, height = int(item["width"]), int(item["height"])
        except (KeyError, TypeError, ValueError):
            continue
        if confidence < min_confidence or width <= 0 or height <= 0:
            continue
        right, bottom = x + width, y + height
        violations = []
        if x < 0 or y < 0 or right > frame_width or bottom > frame_height:
            violations.append("clipped_or_off_screen")
        if (x < safe["left"] or y < safe["top"] or right > safe["right"]
                or bottom > safe["bottom"]):
            violations.append("outside_safe_area")
        word = {
            "text": text, "confidence": round(confidence, 2),
            "bbox": {"x": x, "y": y, "width": width, "height": height},
            "violations": violations,
        }
        words.append(word)
        for violation in violations:
            warnings.append({
                "type": violation, "text": text,
                "bbox": word["bbox"],
            })
    return {"words": words, "warnings": warnings, "safe_area": safe}


def _check_tesseract(languages):
    executable = shutil.which("tesseract")
    if not executable:
        return None, "TESSERACT_UNAVAILABLE"
    try:
        result = subprocess.run(
            [executable, "--list-langs"], capture_output=True, text=True, check=True
        )
    except (OSError, subprocess.CalledProcessError):
        return None, "TESSERACT_LANGUAGE_CHECK_FAILED"
    installed = set(result.stdout.splitlines()[1:])
    missing = [language for language in languages.split("+") if language not in installed]
    if missing:
        return None, "OCR_LANGUAGE_DATA_UNAVAILABLE:" + ",".join(missing)
    return executable, None


def _ocr_image(image, executable, languages):
    with tempfile.TemporaryDirectory(prefix="ng33-caption-ocr-") as directory:
        image_path = Path(directory) / "sample.png"
        image.save(image_path, format="PNG")
        result = subprocess.run(
            [executable, str(image_path), "stdout", "-l", languages, "--psm", "6", "tsv"],
            capture_output=True, text=True, check=True,
        )
    lines = result.stdout.splitlines()
    if not lines:
        return []
    headers = lines[0].split("\t")
    required = {"left", "top", "width", "height", "conf", "text"}
    if not required.issubset(headers):
        raise ValueError("Tesseract returned an unexpected TSV format.")
    indices = {name: headers.index(name) for name in required}
    items = []
    for line in lines[1:]:
        columns = line.split("\t")
        if len(columns) < len(headers):
            continue
        items.append({
            "x": columns[indices["left"]], "y": columns[indices["top"]],
            "width": columns[indices["width"]], "height": columns[indices["height"]],
            "confidence": columns[indices["conf"]], "text": columns[indices["text"]],
        })
    return items


def _sample_video(video_path, interval, width):
    with tempfile.TemporaryDirectory(prefix="ng33-caption-frames-") as directory:
        pattern = Path(directory) / "frame-%06d.png"
        subprocess.run(
            ["ffmpeg", "-hide_banner", "-loglevel", "error", "-i", str(video_path),
             "-vf", f"fps={1.0 / interval},scale={width}:-1:flags=area",
             "-vsync", "0", str(pattern)],
            capture_output=True, text=True, check=True,
        )
        frames = []
        for index, path in enumerate(sorted(Path(directory).glob("frame-*.png"))):
            with Image.open(path) as image:
                frames.append((round(index * interval, 3), image.convert("RGB").copy()))
        return frames


def _write_overlay(frames, output_path, safe_margin):
    if not frames:
        raise ValueError("No sampled frames available for contact sheet.")
    thumb_width = 480
    thumb_height = max(1, round(frames[0][1].height * thumb_width / frames[0][1].width))
    label_height = 28
    columns = 2
    rows = (len(frames) + columns - 1) // columns
    sheet = Image.new("RGB", (columns * thumb_width, rows * (thumb_height + label_height)), "#E9EDF2")
    draw = ImageDraw.Draw(sheet)
    font = ImageFont.load_default()
    for index, (timestamp, image, audit) in enumerate(frames):
        x = (index % columns) * thumb_width
        y = (index // columns) * (thumb_height + label_height)
        thumb = image.resize((thumb_width, thumb_height), Image.Resampling.LANCZOS)
        sheet.paste(thumb, (x, y))
        sx, sy = thumb_width / image.width, thumb_height / image.height
        left, top = safe_margin * thumb_width, safe_margin * thumb_height
        draw.rectangle((x + left, y + top, x + thumb_width - left, y + thumb_height - top),
                       outline="#21A366", width=2)
        for word in audit["words"]:
            box = word["bbox"]
            rect = (x + box["x"] * sx, y + box["y"] * sy,
                    x + (box["x"] + box["width"]) * sx,
                    y + (box["y"] + box["height"]) * sy)
            draw.rectangle(rect, outline="#D92D20" if word["violations"] else "#2563EB", width=2)
        draw.text((x + 7, y + thumb_height + 7),
                  f"{timestamp:.1f}s | OCR words: {len(audit['words'])}",
                  fill="#172033", font=font)
    output = Path(output_path)
    output.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(output, format="PNG", optimize=True)
    return output


def audit_caption_safe_area(video_path, *, sample_interval=1.0, frame_width=640,
                            languages="eng+ben", safe_margin=0.05,
                            min_confidence=35.0, contact_sheet=None):
    """OCR sampled frames and flag caption boxes outside the configured safe area."""
    media = Path(video_path)
    report = {
        "file": str(media), "status": "not_run", "passed": False,
        "errors": [], "warnings": [], "ocr_engine": "tesseract",
        "requested_languages": languages, "available_languages": [],
        "sample_interval_seconds": sample_interval, "safe_margin_fraction": safe_margin,
        "sampled_frame_count": 0, "frames": [], "contact_sheet": None,
        "limitations": [
            "OCR is sampled-frame text recognition, not proof of complete subtitle coverage.",
            "OCR bounding boxes may be inaccurate on stylized, animated, or low-contrast text.",
            "Safe-area compliance is geometric; editorial readability still needs human review.",
        ],
    }
    if sample_interval <= 0 or frame_width < 16 or not 0 <= safe_margin < 0.5:
        report["status"] = "invalid_configuration"
        report["errors"].append("Invalid sampling or safe-area configuration.")
        return report
    if not media.is_file():
        report["status"] = "input_missing"
        report["errors"].append("Video file does not exist.")
        return report
    executable, capability_error = _check_tesseract(languages)
    if capability_error:
        report["status"] = "ocr_unavailable"
        report["warnings"].append(capability_error)
        report["limitations"].append("No OCR results were produced because the requested OCR capability is unavailable.")
        return report
    try:
        lang_result = subprocess.run([executable, "--list-langs"], capture_output=True,
                                     text=True, check=True)
        report["available_languages"] = lang_result.stdout.splitlines()[1:]
        frames = _sample_video(media, sample_interval, frame_width)
    except (OSError, subprocess.CalledProcessError) as exc:
        report["status"] = "processing_error"
        report["errors"].append(f"Video frame sampling failed: {getattr(exc, 'stderr', '') or exc}")
        return report
    if not frames:
        report["status"] = "processing_error"
        report["errors"].append("No video frames could be sampled.")
        return report
    overlays = []
    try:
        for index, (timestamp, image) in enumerate(frames):
            ocr_items = _ocr_image(image, executable, languages)
            audit = evaluate_caption_boxes(ocr_items, image.width, image.height,
                                           safe_margin=safe_margin, min_confidence=min_confidence)
            report["frames"].append({
                "sample_index": index, "timestamp_seconds": timestamp,
                "frame_width": image.width, "frame_height": image.height,
                **audit,
            })
            overlays.append((timestamp, image, audit))
            report["warnings"].extend({
                "timestamp_seconds": timestamp, **warning
            } for warning in audit["warnings"])
        if contact_sheet:
            report["contact_sheet"] = str(_write_overlay(overlays, contact_sheet, safe_margin))
    except (OSError, ValueError, subprocess.CalledProcessError) as exc:
        report["status"] = "processing_error"
        report["errors"].append(f"OCR or report generation failed: {getattr(exc, 'stderr', '') or exc}")
        return report
    report["sampled_frame_count"] = len(frames)
    report["status"] = "completed"
    report["passed"] = not report["warnings"] and not report["errors"]
    if not any(frame["words"] for frame in report["frames"]):
        report["warnings"].append("No readable caption text detected in sampled frames; verify manually.")
        report["passed"] = False
        report["status"] = "completed_no_text_detected"
    return report


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("video", help="Rendered MP4 file")
    parser.add_argument("--sample-interval", type=float, default=1.0)
    parser.add_argument("--languages", default="eng+ben", help="Tesseract language codes, e.g. eng+ben")
    parser.add_argument("--safe-margin", type=float, default=0.05,
                        help="Safe-area inset as a fraction of frame dimensions")
    parser.add_argument("--contact-sheet", help="Optional OCR overlay contact sheet PNG")
    parser.add_argument("--report", help="Optional JSON report path")
    args = parser.parse_args(argv)
    report = audit_caption_safe_area(
        args.video, sample_interval=args.sample_interval, languages=args.languages,
        safe_margin=args.safe_margin, contact_sheet=args.contact_sheet,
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
