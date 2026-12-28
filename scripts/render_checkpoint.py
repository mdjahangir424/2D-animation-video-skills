#!/usr/bin/env python3
"""Render a project with resumable, per-frame PNG checkpoints."""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
import _paths  # noqa: E402,F401

import render
import sfx

SCHEMA_VERSION = 1


def project_fingerprint(cfg: dict) -> str:
    """Hash normalized project settings and every referenced local asset."""
    payload = json.dumps(cfg, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    digest = hashlib.sha256(payload.encode("utf-8"))
    assets = {cfg.get(key) for key in ("audio", "music", "font") if cfg.get(key)}
    for scene in cfg.get("scenes", []):
        for obj in scene.get("objects", []) + scene.get("background_objects", []):
            if obj.get("src"):
                assets.add(obj["src"])
    for value in sorted(assets):
        path = Path(value)
        if not path.is_file():
            raise FileNotFoundError(f"Referenced asset is missing: {path}")
        digest.update(str(path.resolve()).encode("utf-8"))
        with path.open("rb") as stream:
            for chunk in iter(lambda: stream.read(1024 * 1024), b""):
                digest.update(chunk)
    return digest.hexdigest()


def frame_counts(cfg: dict) -> list[int]:
    fps = int(cfg.get("fps", 24))
    return [math.ceil(float(scene["duration"]) * fps) for scene in cfg["scenes"]]


def atomic_json(path: Path, value: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(path.name + ".tmp")
    temporary.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    os.replace(temporary, path)


def initialize_checkpoint(directory: Path, fingerprint: str, total_frames: int, reset: bool = False) -> dict:
    directory.mkdir(parents=True, exist_ok=True)
    manifest_path = directory / "checkpoint.json"
    if reset:
        for item in directory.glob("frame-*.png"):
            item.unlink()
        for item in directory.glob("scene-*-last.png"):
            item.unlink()
        manifest_path.unlink(missing_ok=True)
    if manifest_path.exists():
        state = json.loads(manifest_path.read_text(encoding="utf-8"))
        if state.get("schema_version") != SCHEMA_VERSION:
            raise ValueError("Checkpoint schema is incompatible; use --reset to start over")
        if state.get("project_fingerprint") != fingerprint:
            raise ValueError("Project or assets changed since checkpoint; use --reset to start over")
        if state.get("total_frames") != total_frames:
            raise ValueError("Project frame count changed; use --reset to start over")
        next_frame = max(0, min(int(state.get("next_frame", 0)), total_frames))
        # Roll back to the first missing frame, not merely the last one: a user may
        # have manually removed or partially copied an older checkpoint file.
        for index in range(next_frame):
            if not (directory / f"frame-{index:08d}.png").is_file():
                next_frame = index
                break
        state["next_frame"] = next_frame
        return state
    state = {
        "schema_version": SCHEMA_VERSION,
        "project_fingerprint": fingerprint,
        "total_frames": total_frames,
        "next_frame": 0,
    }
    atomic_json(manifest_path, state)
    return state


def _save_frame(path: Path, frame) -> None:
    temporary = path.with_name(path.stem + ".tmp.png")
    frame.save(temporary, format="PNG")
    os.replace(temporary, path)


def _encode_frames(directory: Path, total: int, size: tuple[int, int], fps: int, silent: Path) -> None:
    width, height = size
    command = [
        "ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgba",
        "-s", f"{width}x{height}", "-r", str(fps), "-i", "-", "-an",
        "-c:v", "libx264", "-crf", "18", "-pix_fmt", "yuv420p",
        "-movflags", "+faststart", str(silent),
    ]
    process = subprocess.Popen(command, stdin=subprocess.PIPE, stderr=subprocess.PIPE)
    try:
        for index in range(total):
            frame = render.Image.open(directory / f"frame-{index:08d}.png").convert("RGBA")
            process.stdin.write(frame.tobytes())
            frame.close()
        process.stdin.close()
        code = process.wait()
        detail = (process.stderr.read() or b"").decode("utf-8", "replace").strip()
        if code:
            raise RuntimeError("FFmpeg encoding failed" + (f": {detail}" if detail else ""))
    except Exception:
        if process.poll() is None:
            try:
                process.stdin.close()
            except (BrokenPipeError, OSError):
                pass
            process.kill()
            process.wait()
        raise
    finally:
        if process.stderr:
            process.stderr.close()


def render_resumable(source: str, output: str, checkpoint_dir: str | None = None, reset: bool = False) -> dict:
    cfg = render.load_config(source)
    width, height, fps = render.validate(cfg)
    size = (width, height)
    counts = frame_counts(cfg)
    total = sum(counts)
    fingerprint = project_fingerprint(cfg)
    destination = Path(output)
    directory = Path(checkpoint_dir) if checkpoint_dir else destination.with_name(destination.stem + ".checkpoint")
    state = initialize_checkpoint(directory, fingerprint, total, reset)
    next_frame = state["next_frame"]
    audio = cfg.get("audio")
    wants_lip_sync = any(
        obj.get("type") == "person" and obj.get("lip_sync")
        for scene in cfg["scenes"] for obj in scene.get("objects", [])
    )
    if wants_lip_sync and not audio:
        raise ValueError("Set top-level 'audio' to use person lip_sync")
    envelope = render.load_audio_envelope(audio, fps) if wants_lip_sync else []
    events = render.sound_events(cfg)
    global_index = 0
    previous = None
    for scene_index, (scene, count) in enumerate(zip(cfg["scenes"], counts)):
        duration = float(scene["duration"])
        transition = scene.get("transition")
        if isinstance(transition, str):
            transition = {"type": transition}
        mode = (transition or {}).get("type")
        length = float((transition or {}).get("duration", 0.5))
        scene_last = directory / f"scene-{scene_index:04d}-last.png"
        if global_index + count <= next_frame:
            if scene_last.exists():
                previous = render.Image.open(scene_last).convert("RGBA")
            global_index += count
            continue
        for local_index in range(count):
            frame_index = global_index + local_index
            if frame_index < next_frame:
                continue
            t = local_index / fps
            level = envelope[frame_index] if frame_index < len(envelope) else 0.0
            raw = render.render_frame(cfg, scene, size, t, level)
            final = raw
            if mode in render.TWO_SCENE_TRANSITIONS:
                if previous is not None and t < length:
                    final = render.compose(previous, raw, mode, render.ease(t / length))
            else:
                final = render.apply_transition(raw, transition, t, duration)
            _save_frame(directory / f"frame-{frame_index:08d}.png", final)
            if local_index == count - 1:
                _save_frame(scene_last, raw)
            state["next_frame"] = frame_index + 1
            atomic_json(directory / "checkpoint.json", state)
            if previous is not None and local_index == 0:
                previous.close()
                previous = None
            if local_index == count - 1:
                if previous is not None:
                    previous.close()
                previous = raw.copy()
        global_index += count
    if previous is not None:
        previous.close()

    destination.parent.mkdir(parents=True, exist_ok=True)
    silent = render._temporary_output_path(destination)
    has_audio = bool(audio or cfg.get("music") or events)
    final_temp = render._temporary_output_path(destination) if has_audio else silent
    try:
        _encode_frames(directory, total, size, fps, silent)
        if has_audio:
            effects = None
            try:
                if events:
                    effects = render._temporary_output_path(destination.with_name(destination.stem + "_sfx.wav"))
                    sfx.write_track(effects, events, total / fps)
                render.mux_audio(silent, cfg, total / fps, final_temp, effects)
            finally:
                if effects:
                    effects.unlink(missing_ok=True)
        os.replace(final_temp, destination)
    finally:
        if silent != destination:
            silent.unlink(missing_ok=True)
        if final_temp != destination and final_temp != silent:
            final_temp.unlink(missing_ok=True)
    state["complete"] = True
    atomic_json(directory / "checkpoint.json", state)
    return {"result": "PASS", "frames": total, "resumed_from_frame": next_frame,
            "output": str(destination), "checkpoint": str(directory)}


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("project", help="Input scene JSON")
    parser.add_argument("output", help="Output MP4 path")
    parser.add_argument("--checkpoint-dir", help="Checkpoint directory (default: OUTPUT.checkpoint)")
    parser.add_argument("--reset", action="store_true", help="Discard this project's existing checkpoints")
    args = parser.parse_args(argv)
    report = render_resumable(args.project, args.output, args.checkpoint_dir, args.reset)
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
