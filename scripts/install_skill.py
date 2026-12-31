#!/usr/bin/env python3
"""Install or package this repository as a Claude skill.

    python scripts/install_skill.py                    # ~/.claude/skills/2d-animation-video
    python scripts/install_skill.py --project DIR      # DIR/.claude/skills/2d-animation-video
    python scripts/install_skill.py --package FILE     # build a .skill (zip) file
    python scripts/install_skill.py --check            # check what rendering needs
"""
import argparse
import shutil
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
NAME = "2d-animation-video"
FILES = ("SKILL.md", "README.md", "LICENSE", "VERSION", "_paths.py", "app.py", "render.py", "motion.py",
         "story.py", "human_voice_evaluation.py", "environment.yml", "run_windows.bat",
         "requirements.txt", "requirements-app.txt", "requirements-speech.txt",
         "requirements-voice.txt")
FOLDERS = ("assets", "audio", "direction", "docs", "engine", "examples", "motiongfx", "packaging", "qa",
           "scripts", "studio", "voice")


def skill_files():
    """Paths, relative to the repository, that belong to the installed skill."""
    paths = [Path(name) for name in FILES if (ROOT / name).is_file()]
    for folder in FOLDERS:
        for path in sorted((ROOT / folder).rglob("*")):
            if path.is_file() and "__pycache__" not in path.parts and path.suffix != ".pyc":
                paths.append(path.relative_to(ROOT))
    return paths


def is_this_skill(folder):
    manifest = folder / "SKILL.md"
    return manifest.is_file() and f"name: {NAME}" in manifest.read_text(encoding="utf-8")[:600]


def install(target):
    """Copy the skill to `target`, replacing an earlier copy of this skill only."""
    target = Path(target).expanduser().resolve()
    if target == ROOT:
        raise SystemExit(f"Already installed here: {target}\nUpdate it with: git pull")
    if ROOT in target.parents:
        raise SystemExit("Choose a folder outside this repository.")
    if (target / ".git").exists():
        raise SystemExit(f"{target} is a git clone. Update it with: git -C \"{target}\" pull")
    if target.exists():
        if any(target.iterdir()) and not is_this_skill(target):
            raise SystemExit(f"{target} holds something else; it was not changed.")
        shutil.rmtree(target)
    for relative in skill_files():
        (target / relative).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(ROOT / relative, target / relative)
    return target


def package(output):
    """Write a .skill file: a zip with one folder that has SKILL.md at its top."""
    output = Path(output).expanduser().resolve()
    output.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(output, "w", zipfile.ZIP_DEFLATED) as archive:
        for relative in skill_files():
            archive.write(ROOT / relative, f"{NAME}/{relative.as_posix()}")
    return output


def check():
    """Print what is ready for rendering. Returns True when nothing is missing."""
    results = [("Python 3.10+", sys.version_info >= (3, 10))]
    try:
        from PIL import features
        results.append(("Pillow", True))
        results.append(("Pillow raqm (Bangla text)", bool(features.check("raqm"))))
    except ImportError:
        results.append(("Pillow", False))
    results.append(("FFmpeg", shutil.which("ffmpeg") is not None))
    for label, ok in results:
        print(f"{'OK     ' if ok else 'MISSING'}  {label}")
    return all(ok for _, ok in results)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    where = parser.add_mutually_exclusive_group()
    where.add_argument("--project", metavar="DIR", help="install into one project")
    where.add_argument("--package", metavar="FILE", help="build a .skill file instead")
    where.add_argument("--check", action="store_true", help="only check requirements")
    args = parser.parse_args(argv)
    if args.check:
        return 0 if check() else 1
    if args.package:
        print(f"Packaged: {package(args.package)}")
        return 0
    base = Path(args.project) if args.project else Path.home()
    target = install(base / ".claude" / "skills" / NAME)
    print(f"Installed: {target}")
    print(f"Next: python -m pip install -r \"{target / 'requirements.txt'}\"")
    print(f"Then in Claude Code type: /{NAME}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
