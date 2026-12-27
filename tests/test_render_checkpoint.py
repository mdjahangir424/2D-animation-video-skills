import json
from pathlib import Path

import pytest

from scripts import render_checkpoint as checkpoint


def test_checkpoint_initializes_and_resumes_next_frame(tmp_path):
    state = checkpoint.initialize_checkpoint(tmp_path, "abc123", 12)
    assert state["next_frame"] == 0
    frame = tmp_path / "frame-00000000.png"
    frame.write_bytes(b"frame")
    state["next_frame"] = 1
    checkpoint.atomic_json(tmp_path / "checkpoint.json", state)

    resumed = checkpoint.initialize_checkpoint(tmp_path, "abc123", 12)
    assert resumed["next_frame"] == 1


def test_checkpoint_rejects_changed_project(tmp_path):
    checkpoint.initialize_checkpoint(tmp_path, "original", 12)
    with pytest.raises(ValueError, match="changed"):
        checkpoint.initialize_checkpoint(tmp_path, "modified", 12)


def test_checkpoint_rolls_back_manifest_if_last_frame_is_missing(tmp_path):
    state = checkpoint.initialize_checkpoint(tmp_path, "abc123", 12)
    state["next_frame"] = 2
    (tmp_path / "frame-00000000.png").write_bytes(b"frame")
    checkpoint.atomic_json(tmp_path / "checkpoint.json", state)

    resumed = checkpoint.initialize_checkpoint(tmp_path, "abc123", 12)
    assert resumed["next_frame"] == 1


def test_checkpoint_reset_discards_old_frames(tmp_path):
    (tmp_path / "frame-00000000.png").write_bytes(b"old")
    checkpoint.initialize_checkpoint(tmp_path, "new", 12, reset=True)
    assert not (tmp_path / "frame-00000000.png").exists()
    state = json.loads((tmp_path / "checkpoint.json").read_text(encoding="utf-8"))
    assert state["next_frame"] == 0


def test_project_fingerprint_includes_referenced_asset_content(tmp_path):
    asset = tmp_path / "voice.wav"
    asset.write_bytes(b"first")
    cfg = {"audio": str(asset), "scenes": []}
    first = checkpoint.project_fingerprint(cfg)
    asset.write_bytes(b"second")
    second = checkpoint.project_fingerprint(cfg)
    assert first != second

def test_checkpoint_rolls_back_to_first_missing_older_frame(tmp_path):
    state = checkpoint.initialize_checkpoint(tmp_path, "abc123", 12)
    state["next_frame"] = 3
    (tmp_path / "frame-00000000.png").write_bytes(b"frame")
    (tmp_path / "frame-00000002.png").write_bytes(b"frame")
    checkpoint.atomic_json(tmp_path / "checkpoint.json", state)

    resumed = checkpoint.initialize_checkpoint(tmp_path, "abc123", 12)
    assert resumed["next_frame"] == 1
