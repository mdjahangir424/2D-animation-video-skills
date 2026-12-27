import pytest

import audio_timeline


def test_normalize_track_defaults_and_fades():
    result = audio_timeline.normalize_track({"fade_in": 1, "fade_out": 2}, 10)
    assert result == {"trim_start": 0, "trim_end": 10, "fade_in": 1,
                      "fade_out": 2, "automation": []}


@pytest.mark.parametrize("settings", [
    {"trim_start": -1}, {"trim_start": 4, "trim_end": 3},
    {"fade_in": -1}, {"fade_in": 4, "fade_out": 4},
    {"automation": [{"at": 2, "gain": 1}, {"at": 1, "gain": 0.5}]},
    {"automation": [{"at": 1, "gain": 3}]},
])
def test_invalid_audio_settings_are_rejected(settings):
    with pytest.raises(ValueError):
        audio_timeline.normalize_track(settings, 5)


def test_automation_expression_has_linear_keyframes():
    expression = audio_timeline.automation_expression(
        [{"at": 0, "gain": 0}, {"at": 4, "gain": 2}], 1)
    assert "lt(t\\,4.000)" in expression
    assert "0.500000" in expression


def test_filter_contains_trim_volume_and_fades():
    cfg = {"audio_timeline": {"voice": {
        "trim_start": 1, "trim_end": 8, "fade_in": 0.5, "fade_out": 1,
        "automation": [{"at": 0, "gain": 0.5}, {"at": 7, "gain": 1.0}],
    }}}
    result = audio_timeline.ffmpeg_audio_filter("voice", cfg, 10)
    assert "atrim=start=1.000:end=8.000" in result
    assert "volume=" in result and "eval=frame" in result
    assert "afade=t=in" in result and "afade=t=out:st=6.000" in result


def test_unknown_track_is_rejected():
    with pytest.raises(ValueError):
        audio_timeline.ffmpeg_audio_filter("sfx", {}, 10)
