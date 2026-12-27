import json

import pytest

import project_store


def sample():
    return {
        "width": 720,
        "height": 1280,
        "fps": 24,
        "scenes": [
            {"duration": 2.5, "environment": "village", "captions": [{"text": "বাংলা"}]},
            {"duration": 3, "environment": "field", "captions": []},
        ],
    }


def test_project_round_trip_preserves_bengali_and_scene_data():
    config = sample()
    payload = project_store.dumps(config, "my_story.mp4")
    restored, filename = project_store.loads(payload)
    assert restored == config
    assert filename == "my_story.mp4"


def test_project_rejects_unknown_format_and_version():
    with pytest.raises(ValueError, match="not a Bangla"):
        project_store.loads(b'{"format":"other"}')
    doc = {"format": project_store.FORMAT, "project_version": 99, "config": sample()}
    with pytest.raises(ValueError, match="Unsupported project version"):
        project_store.loads(json.dumps(doc))


@pytest.mark.parametrize("change", [
    {"width": True},
    {"fps": 0},
    {"height": 9000},
    {"scenes": []},
    {"scenes": [{"duration": 0}]},
    {"scenes": [{"duration": 3601}]},
])
def test_invalid_project_data_is_rejected(change):
    config = sample()
    config.update(change)
    with pytest.raises(ValueError):
        project_store.dumps(config)


def test_download_filename_is_sanitized():
    assert project_store.safe_project_filename("../../My Story") == "My_Story.json"


def test_scene_timeline_has_cumulative_boundaries_and_labels():
    segments = project_store.timeline_segments(sample())
    assert [item["start"] for item in segments] == [0.0, 2.5]
    assert [item["end"] for item in segments] == [2.5, 5.5]
    assert segments[0]["label"] == "বাংলা"
    assert segments[1]["label"] == "field"


def test_scene_timeline_rejects_invalid_config():
    with pytest.raises(ValueError):
        project_store.timeline_segments({"width": 720, "height": 1280, "fps": 24, "scenes": []})


def test_project_output_filename_keeps_single_mp4_extension():
    config, filename = project_store.loads(project_store.dumps(sample(), "my_story.mp4"))
    assert filename == "my_story.mp4"
