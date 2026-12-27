import json
import shutil
from pathlib import Path

import pytest

import render


def test_worker_count_is_capped_by_frame_memory():
    assert render.worker_count(100, (1920, 1080), memory_budget_mb=64) == 2
    assert render.worker_count(100, (320, 180), memory_budget_mb=64) <= 8


def test_worker_count_rejects_invalid_memory_budget():
    with pytest.raises(ValueError, match="memory_budget_mb"):
        render.worker_count(100, (640, 360), memory_budget_mb=0)


def test_worker_count_rejects_invalid_dimensions():
    with pytest.raises(ValueError, match="dimensions"):
        render.worker_count(100, (0, 360), memory_budget_mb=64)


def test_temporary_output_path_uses_target_directory(tmp_path):
    target = tmp_path / "render.mp4"
    temporary = render._temporary_output_path(target)
    assert temporary.parent == target.parent
    assert temporary != target
    assert ".partial.mp4" in temporary.name
    assert not temporary.exists()


@pytest.mark.skipif(shutil.which("ffmpeg") is None, reason="FFmpeg is not installed")
def test_failed_audio_mux_preserves_previous_completed_output(tmp_path, monkeypatch):
    source = tmp_path / "scene.json"
    audio = tmp_path / "voice.wav"
    output = tmp_path / "final.mp4"
    audio.write_bytes(b"placeholder")
    output.write_bytes(b"previous-complete-output")
    scene = {
        "width": 64, "height": 64, "fps": 2, "audio": str(audio),
        "scenes": [{"duration": 1, "background": "#FFFFFF", "objects": []}],
    }
    source.write_text(json.dumps(scene), encoding="utf-8")

    def fail_mux(*args, **kwargs):
        raise RuntimeError("simulated mux failure")

    monkeypatch.setattr(render, "mux_audio", fail_mux)
    with pytest.raises(RuntimeError, match="simulated mux failure"):
        render.main(str(source), str(output))

    assert output.read_bytes() == b"previous-complete-output"
    assert not list(tmp_path.glob(".*.partial.mp4"))


def test_benchmark_script_reports_requested_resolution():
    from scripts.render_benchmark import benchmark
    report = benchmark(160, 90, 0.25, 4)
    assert report["resolution"] == "160x90"
    assert report["frames_rendered"] == 1
    assert report["workers_selected"] >= 1
    assert report["rendered_fps"] > 0
