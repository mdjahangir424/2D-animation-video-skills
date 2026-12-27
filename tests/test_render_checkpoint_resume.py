import json
from pathlib import Path

from PIL import Image

from scripts import render_checkpoint as checkpoint


def test_render_resumes_after_mid_scene_interruption(tmp_path, monkeypatch):
    project = tmp_path / "project.json"
    project.write_text(json.dumps({
        "width": 64,
        "height": 64,
        "fps": 2,
        "scenes": [
            {"duration": 1, "background": "#112233"},
            {"duration": 1, "background": "#445566",
             "transition": {"type": "crossfade", "duration": 0.5}},
        ],
    }), encoding="utf-8")
    output = tmp_path / "result.mp4"
    real_render_frame = checkpoint.render.render_frame
    calls = {"count": 0}

    def interrupted_render(cfg, scene, size, t, level=0.0):
        calls["count"] += 1
        if calls["count"] == 4:
            raise RuntimeError("simulated power loss")
        return real_render_frame(cfg, scene, size, t, level)

    monkeypatch.setattr(checkpoint.render, "render_frame", interrupted_render)
    try:
        checkpoint.render_resumable(str(project), str(output))
        assert False, "the first render should be interrupted"
    except RuntimeError as exc:
        assert "simulated power loss" in str(exc)

    manifest = json.loads(
        (tmp_path / "result.checkpoint" / "checkpoint.json").read_text(encoding="utf-8")
    )
    assert manifest["next_frame"] == 3
    assert not output.exists()

    resumed_calls = {"count": 0}

    def resumed_render(cfg, scene, size, t, level=0.0):
        resumed_calls["count"] += 1
        return real_render_frame(cfg, scene, size, t, level)

    def encode_frames(directory, total, size, fps, silent):
        assert total == 4
        assert all((directory / f"frame-{i:08d}.png").is_file() for i in range(total))
        # A lightweight encoder stand-in keeps this integration test deterministic;
        # frame generation, checkpoint recovery and final atomic publication are real.
        Path(silent).write_bytes(b"test-mp4")

    monkeypatch.setattr(checkpoint.render, "render_frame", resumed_render)
    monkeypatch.setattr(checkpoint, "_encode_frames", encode_frames)

    report = checkpoint.render_resumable(str(project), str(output))

    assert resumed_calls["count"] == 1
    assert report["resumed_from_frame"] == 3
    assert report["result"] == "PASS"
    assert output.read_bytes() == b"test-mp4"
    manifest = json.loads(
        (tmp_path / "result.checkpoint" / "checkpoint.json").read_text(encoding="utf-8")
    )
    assert manifest["next_frame"] == 4
    assert manifest["complete"] is True
