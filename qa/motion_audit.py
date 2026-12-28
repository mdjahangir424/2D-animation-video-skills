"""Print character continuity and approximate pose-overlap diagnostics for a scene JSON file."""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import _paths  # noqa: E402,F401  (adds the project folders)

import argparse
import json
from pathlib import Path

from motion_diagnostics import (
    approximate_pose_overlaps,
    character_continuity_warnings,
    validate_motion_timeline,
    limb_collision_warnings,
)


def audit_project(config):
    scenes = config.get("scenes", [])
    timeline_count = 0
    overlaps = []
    limb_collisions = []
    for scene_index, scene in enumerate(scenes, 1):
        for obj in scene.get("objects", []):
            if obj.get("type") != "person":
                continue
            validate_motion_timeline(obj.get("actions", []), float(scene.get("duration", 0)))
            timeline_count += 1
        overlaps.extend(
            {"scene": scene_index, **item}
            for item in approximate_pose_overlaps(scene.get("objects", []))
        )
        duration = float(scene.get("duration", 0))
        sample_times = sorted({0.0, duration * 0.5, max(0.0, duration - 0.001)})
        for sample_time in sample_times:
            limb_collisions.extend(
                {"scene": scene_index, **item}
                for item in limb_collision_warnings(scene.get("objects", []), sample_time)
            )
    return {
        "character_timelines_checked": timeline_count,
        "continuity_warnings": character_continuity_warnings(scenes),
        "approximate_pose_overlap_hints": overlaps,
        "limb_collision_hints": limb_collisions,
        "note": "Overlap hints are broad-phase estimates; review rendered frames before changing blocking.",
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("project", type=Path, help="Scene JSON project to audit")
    args = parser.parse_args()
    config = json.loads(args.project.read_text(encoding="utf-8"))
    print(json.dumps(audit_project(config), ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
