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
