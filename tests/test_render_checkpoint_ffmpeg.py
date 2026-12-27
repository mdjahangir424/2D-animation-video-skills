import json
import shutil
from pathlib import Path

import pytest

from scripts import render_checkpoint as checkpoint
from media_qa import audit_media


@pytest.mark.skipif(
    not shutil.which("ffmpeg") or not shutil.which("ffprobe"),
    reason="FFmpeg and ffprobe are required for real encoder recovery validation",
)
def test_interrupted_render_resumes_and_encodes_real_mp4(tmp_path, monkeypatch):
    project = tmp_path / "project.json"
    project.write_text(json.dumps({
        "width": 64,
        "height": 64,
        "fps": 4,
        "scenes": [
            {"duration": 1, "background": "#18324A"},
            {"duration": 1, "background": "#B36A42",
             "transition": {"type": "crossfade", "duration": 0.5}},
        ],
    }), encoding="utf-8")
    output = tmp_path / "recovered.mp4"
    old_output = b"previous-complete-output"
    output.write_bytes(old_output)

    original = checkpoint.render.render_frame
    calls = {"count": 0}

    def interrupt_after_five_frames(cfg, scene, size, t, level=0.0):
        calls["count"] += 1
        if calls["count"] == 6:
            raise RuntimeError("simulated process interruption")
        return original(cfg, scene, size, t, level)

    monkeypatch.setattr(checkpoint.render, "render_frame", interrupt_after_five_frames)
    with pytest.raises(RuntimeError, match="simulated process interruption"):
        checkpoint.render_resumable(str(project), str(output))

    manifest_path = tmp_path / "recovered.checkpoint" / "checkpoint.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    assert manifest["next_frame"] == 5
    assert output.read_bytes() == old_output

    monkeypatch.setattr(checkpoint.render, "render_frame", original)
    report = checkpoint.render_resumable(str(project), str(output))

    assert report["result"] == "PASS"
    assert report["resumed_from_frame"] == 5
    assert output.is_file() and output.stat().st_size > 0
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    assert manifest["next_frame"] == 8
    assert manifest["complete"] is True

    qa = audit_media(output)
    assert qa["passed"], qa["errors"]
    assert qa["video"]["width"] == 64
    assert qa["video"]["height"] == 64
    assert qa["decode_check"] == "passed"
