"""Generate deterministic character action contact sheets for visual regression review."""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import _paths  # noqa: E402,F401  (adds the project folders)

import argparse
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

from characters import PRESETS, draw_person

ACTIONS = (
    ("idle", {"arm_pose": "idle"}),
    ("wave", {"arm_pose": "wave"}),
    ("point", {"arm_pose": "point"}),
    ("clap", {"arm_pose": "clap"}),
    ("walk", {"walk": True, "gait": "walk"}),
)


def build_contact_sheet(output, cell_width=240, cell_height=260):
    """Render each preset/action combination to a PNG contact sheet."""
    output = Path(output)
    columns = len(ACTIONS) + 1
    rows = len(PRESETS)
    sheet = Image.new("RGB", (columns * cell_width, (rows + 1) * cell_height), "#F1F4F8")
    draw = ImageDraw.Draw(sheet)
    font = ImageFont.load_default()
    draw.text((12, 12), "Character / Action", fill="#172033", font=font)
    for column, (label, _) in enumerate(ACTIONS, 1):
        draw.text((column * cell_width + 12, 12), label, fill="#172033", font=font)
    for row, preset in enumerate(PRESETS):
        top = (row + 1) * cell_height
        draw.text((12, top + 12), preset, fill="#172033", font=font)
        for column, (label, state) in enumerate(ACTIONS, 1):
            cell = Image.new("RGBA", (cell_width, cell_height), "#FFFFFF")
            obj = {"type": "person", "preset": preset, "x": cell_width / 2,
                   "y": cell_height - 18, "size": 170, "expression": "smile", **state}
            draw_person(cell, obj, 0.42 if label == "walk" else 0.0)
            sheet.paste(cell.convert("RGB"), (column * cell_width, top))
            draw.text((column * cell_width + 8, top + 8), label, fill="#526176", font=font)
    output.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(output, format="PNG", optimize=True)
    return output


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=Path("artifacts/ng2-character-contact-sheet.png"))
    args = parser.parse_args()
    path = build_contact_sheet(args.output)
    print(f"Generated character regression sheet: {path}")


if __name__ == "__main__":
    main()
