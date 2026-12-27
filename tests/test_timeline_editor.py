import pytest

import timeline_editor


def sample():
    return {
        "width": 1280, "height": 720, "fps": 24, "audio": "voices.wav", "music": "music.wav",
        "scenes": [
            {
                "duration": 5, "environment": "village",
                "objects": [{"type": "person", "name": "রহিম"}],
                "captions": [{"start": 1, "end": 3, "text": "আসছি!", "speaker": "রহিম"}],
                "sounds": [{"at": 3.5, "name": "pop"}],
            },
            {
                "duration": 4, "environment": "field",
                "objects": [{"type": "person", "name": "ময়না"}],
                "captions": [{"start": 0.5, "end": 2, "text": "এসো।"}],
                "sounds": [{"at": 0, "name": "birds", "duration": 4}],
            },
        ],
    }


def test_builds_six_tracks_with_absolute_scene_offsets():
    result = timeline_editor.build_tracks(sample())
    assert result["duration"] == 9
    assert list(result["tracks"]) == ["Video", "Character", "Dialogue", "Voice", "Music", "SFX"]
    second_caption = result["tracks"]["Dialogue"][1]
    assert (second_caption["start"], second_caption["end"]) == (5.5, 7)
    assert result["tracks"]["Voice"][0]["end"] == 9
    assert result["tracks"]["Music"][0]["end"] == 9


def test_caption_clip_can_move_and_trim_without_mutating_original():
    config = sample()
    edited = timeline_editor.edit_clip(config, "scene:1:caption:0", 6, 7.25)
    assert edited["scenes"][1]["captions"][0]["start"] == 1
    assert edited["scenes"][1]["captions"][0]["end"] == 2.25
    assert config["scenes"][1]["captions"][0]["start"] == 0.5


def test_sfx_clip_can_move_and_trim():
    edited = timeline_editor.edit_clip(sample(), "scene:0:sound:0", 2, 2.4)
    assert edited["scenes"][0]["sounds"][0]["at"] == 2
    assert edited["scenes"][0]["sounds"][0]["duration"] == 0.4


@pytest.mark.parametrize(("start", "end"), [(-1, 2), (2, 2), (3, 2), (0, 6)])
def test_rejects_invalid_or_out_of_scene_clip_ranges(start, end):
    with pytest.raises(ValueError):
        timeline_editor.edit_clip(sample(), "scene:0:caption:0", start, end)


def test_locked_video_character_voice_and_music_tracks_cannot_be_edited():
    for clip_id in ("scene:0", "scene:0:character:0", "project:voice", "project:music"):
        with pytest.raises(ValueError, match="locked"):
            timeline_editor.edit_clip(sample(), clip_id, 0, 1)


def test_unknown_clip_is_rejected():
    with pytest.raises(ValueError, match="not found"):
        timeline_editor.edit_clip(sample(), "missing", 0, 1)


def test_split_caption_preserves_text_and_creates_two_adjacent_clips():
    edited = timeline_editor.split_clip(sample(), "scene:0:caption:0", 2)
    clips = edited["scenes"][0]["captions"]
    assert [(item["start"], item["end"]) for item in clips] == [(1, 2), (2, 3)]
    assert clips[0]["text"] == clips[1]["text"] == "আসছি!"


def test_split_sfx_preserves_event_and_splits_duration():
    config = sample()
    config["scenes"][0]["sounds"][0]["duration"] = 0.5
    edited = timeline_editor.split_clip(config, "scene:0:sound:0", 3.7)
    sounds = edited["scenes"][0]["sounds"]
    assert [(item["at"], item["duration"]) for item in sounds] == [(3.5, 0.2), (3.7, 0.3)]


def test_split_rejects_clip_boundaries():
    with pytest.raises(ValueError, match="strictly inside"):
        timeline_editor.split_clip(sample(), "scene:0:caption:0", 1)


def test_duplicate_caption_is_placed_after_original():
    edited = timeline_editor.duplicate_clip(sample(), "scene:0:caption:0")
    clips = edited["scenes"][0]["captions"]
    assert [(item["start"], item["end"]) for item in clips] == [(1, 3), (3, 5)]
    assert {k: v for k, v in clips[0].items() if k not in ("start", "end")} == {\n        k: v for k, v in clips[1].items() if k not in ("start", "end")\n    }\n

def test_duplicate_rejects_copy_outside_scene():
    with pytest.raises(ValueError, match="inside its original scene"):
        timeline_editor.duplicate_clip(sample(), "scene:1:sound:0")


def test_delete_caption_and_sfx():
    caption = timeline_editor.delete_clip(sample(), "scene:0:caption:0")
    sound = timeline_editor.delete_clip(sample(), "scene:0:sound:0")
    assert caption["scenes"][0]["captions"] == []
    assert sound["scenes"][0]["sounds"] == []


@pytest.mark.parametrize(("track", "volume", "key"), [
    ("Voice", 0.75, "voice_volume"), ("Music", 0.35, "music_volume"),
])
def test_track_volume_is_saved_without_mutating_original(track, volume, key):
    config = sample()
    edited = timeline_editor.set_track_volume(config, track, volume)
    assert edited[key] == volume
    assert key not in config


@pytest.mark.parametrize("volume", [-0.1, 2.1, float("nan")])
def test_track_volume_rejects_invalid_values(volume):
    with pytest.raises(ValueError):
        timeline_editor.set_track_volume(sample(), "Voice", volume)


def test_only_voice_and_music_accept_project_level_volume():
    with pytest.raises(ValueError, match="Only Voice and Music"):
        timeline_editor.set_track_volume(sample(), "SFX", 0.5)


def test_waveform_sample_count_is_validated():
    with pytest.raises(ValueError, match="sample_count"):
        timeline_editor.waveform_samples("unused.wav", 2)
