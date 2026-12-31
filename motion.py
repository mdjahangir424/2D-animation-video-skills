#!/usr/bin/env python3
"""Make motion-graphics videos from a JSON project.

    python motion.py project.json out.mp4          # also .mov .webm .gif, or a folder ending in _png
    python motion.py --preview project.json sheet.png
    python motion.py --draft project.json out.mp4  # half size, quick check
    python motion.py --list                        # templates, animations, transitions, themes
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import _paths  # noqa: E402,F401
import mg_engine  # noqa: E402
import mg_templates  # noqa: E402
from mg_core import EASINGS, THEMES  # noqa: E402


def catalogue():
    groups = (("templates", mg_templates.TEMPLATES), ("themes", THEMES), ("formats", mg_engine.FORMATS),
              ("layers", mg_engine.LAYER_TYPES), ("in/out", mg_engine.IN_OUT), ("loops", mg_engine.LOOPS),
              ("easings", EASINGS), ("transitions", mg_engine.TRANSITIONS),
              ("backgrounds", mg_engine.BACKGROUNDS))
    return "\n".join(f"{name}: {', '.join(values)}" for name, values in groups)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("project", nargs="?")
    parser.add_argument("output", nargs="?")
    parser.add_argument("--preview", action="store_true", help="save a contact sheet instead of a video")
    parser.add_argument("--draft", action="store_true", help="render at half size")
    parser.add_argument("--format", choices=list(mg_engine.FORMATS), help="override the frame shape")
    parser.add_argument("--theme", choices=list(THEMES), help="override the theme")
    parser.add_argument("--list", action="store_true", help="show everything that can be used")
    args = parser.parse_args(argv)
    if args.list:
        print(catalogue())
        return 0
    if not args.project or not args.output:
        parser.error("give a project file and an output name")
    try:
        path = Path(args.project)
        cfg = json.loads(path.read_text(encoding="utf-8"))
        if args.draft:
            cfg["scale"] = 0.5
        if args.format:
            cfg["format"] = args.format
        if args.theme:
            cfg["theme"] = args.theme
        # files named in the project are found next to it
        cfg = mg_engine.load_project(cfg, path.resolve().parent)
        if args.preview:
            mg_engine.preview(cfg, args.output)
        else:
            mg_engine.export(cfg, args.output)
    except Exception as exc:
        print(f"Motion error: {exc}", file=sys.stderr)
        return 1
    print(f"Saved: {args.output}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
