#!/usr/bin/env python3
"""Render a deterministic cinematic story into landscape and portrait visual QA sheets."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parents[1]
# Scripts execute with scripts/ as sys.path[0]; add the repository root so
# the renderer and story compiler modules at the root can be imported.
import sys
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
import _paths  # noqa: E402,F401

import render
import story
SCRIPT = """Rahim = boy
Moyna = girl
@ village | morning
Rahim: আজ সকালে মাঠে একটা অদ্ভুত শব্দ শুনলাম।
Moyna: কীসের শব্দ? চলো দেখি।
Rahim (reaction): আরে, তুমি ঠিকই বলেছ!
Moyna (insert): ওই যে গাছের নিচে ছোট্ট বাছুরটা!
বর্ণনা: দিনের শেষে সবাই বাছুরটাকে বাড়ি ফিরিয়ে দিল।
"""

EXPECTED = ("medium", "medium", "closeup", "closeup", "wide")


def build_visual_sheet(portrait: bool, output: Path) -> dict:
    """Compile and render every authored shot; fail if framing collapses or is blank."""
    cfg = story.build(SCRIPT, portrait=portrait)
    scene = cfg["scenes"][0]
    shots = scene.get("shots", [])
    actual = tuple(item["shot"] for item in shots)
    if actual != EXPECTED:
        raise AssertionError(f"Expected cinematic shot sequence {EXPECTED}, got {actual}")
    width, height = cfg["width"], cfg["height"]
    samples = []
    hashes = set()
    for item in shots:
        frame = render.render_frame(cfg, scene, (width, height), float(item["at"]) + 0.08)
        if frame.getbbox() is None:
            raise AssertionError(f"Blank rendered frame for shot {item}")
        digest = hashlib.sha256(frame.tobytes()).hexdigest()
        hashes.add(digest)
        thumb = frame.convert("RGB")
        thumb.thumbnail((360, 360))
        samples.append((item, thumb.copy()))
    if len(hashes) < 3:
        raise AssertionError("Cinematic shot samples are visually indistinguishable")
    columns = 2
    cell_w, cell_h = 380, 420 if portrait else 260
    sheet = Image.new("RGB", (columns * cell_w, ((len(samples) + 1) // columns) * cell_h), "#182334")
    draw = ImageDraw.Draw(sheet)
    for index, (item, thumb) in enumerate(samples):
        x, y = (index % columns) * cell_w, (index // columns) * cell_h
        thumb.thumbnail((cell_w - 20, cell_h - 48))
        sheet.paste(thumb, (x + 10, y + 34))
        draw.text((x + 10, y + 10), f'{item["shot"]} | {item.get("beat_type", "dialogue")}', fill="white")
    output.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(output)
    return {
        "orientation": "portrait" if portrait else "landscape",
        "resolution": f"{width}x{height}",
        "shots": [{"shot": item["shot"], "target": item.get("target"),
                   "beat_type": item.get("beat_type")} for item in shots],
        "distinct_rendered_frames": len(hashes),
        "visual_sheet": output.name,
        "result": "PASS",
    }


def main() -> None:
    out = ROOT / "e2e-output" / "cinematic"
    reports = [
        build_visual_sheet(False, out / "cinematic-landscape.png"),
        build_visual_sheet(True, out / "cinematic-portrait.png"),
    ]
    report = {"result": "PASS", "acceptance": "cinematic shot sequence and rendered-frame differentiation",
              "renders": reports}
    (out / "cinematic-visual-report.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(report, ensure_ascii=True, indent=2))


if __name__ == "__main__":
    main()
