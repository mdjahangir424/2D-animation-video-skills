from pathlib import Path

import pytest

from scripts.render_duration_e2e import build_config, DURATION_SCENES, FPS, HEIGHT, WIDTH


@pytest.mark.parametrize("duration", [60, 300])
def test_e2e_story_config_has_expected_duration_and_scene_count(tmp_path, duration):
    config = build_config(duration, tmp_path / "synthetic.m4a")
    assert len(config["scenes"]) == DURATION_SCENES[duration]
    assert sum(scene["duration"] for scene in config["scenes"]) == duration
    assert config["fps"] == FPS
    assert (config["width"], config["height"]) == (WIDTH, HEIGHT)
    assert all(scene["objects"] for scene in config["scenes"])
    assert all(any(obj.get("type") == "person" and obj.get("lip_sync")
                   for obj in scene["objects"]) for scene in config["scenes"])


def test_e2e_builder_rejects_unsupported_duration(tmp_path):
    with pytest.raises(ValueError, match="60 or 300"):
        build_config(90, tmp_path / "synthetic.m4a")
