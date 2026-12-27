import pytest

from cinematography import (choose_shot, classify_beat, conversation_partner, gaze_offset, safe_frame_contains)


def test_explicit_camera_direction_overrides_inference():
    assert choose_shot({"speaker": "রাহিম", "mods": ["sad", "medium"]}) == "medium"
    assert choose_shot({"speaker": "রাহিম", "mods": ["angry"]}) == "closeup"


def test_narration_uses_establishing_wide_shot():
    assert choose_shot({"speaker": None, "mods": []}) == "wide"


def test_gaze_offset_points_toward_partner_and_is_bounded():
    assert gaze_offset(100, 500) == 32
    assert gaze_offset(500, 100) == -32
    assert gaze_offset(100, 100) == 0


@pytest.mark.parametrize("values", [
    (float("nan"), 2, 32), (0, float("inf"), 32), (0, 1, 41), (0, 1, -1),
])
def test_gaze_offset_rejects_invalid_values(values):
    with pytest.raises(ValueError):
        gaze_offset(*values)


def test_conversation_partner_prefers_next_different_speaker():
    beats = [{"speaker": "মা"}, {"speaker": "রাহিম"}, {"speaker": "মা"}]
    assert conversation_partner("মা", 0, beats, ["মা", "রাহিম"]) == "রাহিম"


def test_conversation_partner_falls_back_to_previous_different_speaker():
    beats = [{"speaker": "রাহিম"}, {"speaker": "মা"}, {"speaker": "মা"}]
    assert conversation_partner("মা", 1, beats, ["মা", "রাহিম"]) == "রাহিম"



@pytest.mark.parametrize(("beat", "expected"), [
    ({"speaker": "মা", "mods": ["reaction"]}, "reaction"),
    ({"speaker": "মা", "mods": ["insert"]}, "insert"),
    ({"speaker": None, "text": "দিনের শেষে সবাই বাড়ি ফিরল", "mods": []}, "closing"),
    ({"speaker": "রাহিম", "mods": ["sad"]}, "reaction"),
])
def test_cinematic_beat_classification(beat, expected):
    assert classify_beat(beat) == expected


def test_special_beats_map_to_existing_renderer_shots():
    assert choose_shot({"speaker": "মা", "mods": ["reaction"]}) == "closeup"
    assert choose_shot({"speaker": "মা", "mods": ["insert"]}) == "closeup"
    assert choose_shot({"speaker": None, "text": "দিনের শেষে সবাই বাড়ি ফিরল"}) == "wide"


@pytest.mark.parametrize(("width", "height"), [(1280, 720), (720, 1280)])
def test_safe_frame_accepts_subject_inside_landscape_and_portrait(width, height):
    assert safe_frame_contains(width / 2, height / 2, width * .2, height * .2,
                               width, height, margin=.05)


@pytest.mark.parametrize(("width", "height"), [(1280, 720), (720, 1280)])
def test_safe_frame_rejects_subject_crossing_safe_margin(width, height):
    assert not safe_frame_contains(width * .08, height / 2, width * .08, height * .1,
                                   width, height, margin=.05)


def test_safe_frame_rejects_invalid_geometry():
    with pytest.raises(ValueError):
        safe_frame_contains(10, 10, -1, 2, 100, 100)
