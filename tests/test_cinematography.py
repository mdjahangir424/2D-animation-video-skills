import pytest

from cinematography import choose_shot, conversation_partner, gaze_offset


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
