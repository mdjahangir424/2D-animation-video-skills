import json
import wave

import pytest

import audio_qa
import audio_timeline
import sfx


def test_sfx_envelope_normalizes_and_rejects_out_of_range_keyframes():
    result = audio_timeline.normalize_sfx_event({
        "volume": 0.8, "fade_in": 0.2, "fade_out": 0.3,
        "automation": [{"at": 0, "gain": 0.25}, {"at": 2, "gain": 1.5}],
    }, 2.5)
    assert result["volume"] == 0.8
    assert result["fade_in"] == 0.2
    assert result["automation"][-1]["gain"] == 1.5
    with pytest.raises(ValueError):
        audio_timeline.normalize_sfx_event({"fade_in": 2, "fade_out": 2}, 3)


def test_gain_automation_interpolates_and_holds_endpoints():
    points = [{"at": 0, "gain": 0.2}, {"at": 2, "gain": 1.0}]
    assert audio_timeline.gain_at(points, -1) == 0.2
    assert audio_timeline.gain_at(points, 1) == pytest.approx(0.6)
    assert audio_timeline.gain_at(points, 3) == 1.0


def test_curve_preview_is_sampled_and_bounded():
    curve = audio_timeline.curve_preview(
        [{"at": 0, "gain": 0.0}, {"at": 2, "gain": 1.0}], 2, samples=5)
    assert len(curve) == 5
    assert curve[0] == {"time": 0.0, "gain": 0.0}
    assert curve[-1] == {"time": 2.0, "gain": 1.0}


def test_sfx_write_track_applies_fade_and_automation(tmp_path, monkeypatch):
    monkeypatch.setattr(sfx, "synth", lambda name, duration: [0.5] * int(duration * sfx.RATE))
    output = tmp_path / "sfx.wav"
    sfx.write_track(output, [{
        "name": "pop", "at": 0, "duration": 1.0, "volume": 0.5,
        "fade_in": 0.2, "fade_out": 0.2,
        "automation": [{"at": 0, "gain": 0.0}, {"at": 0.5, "gain": 1.0}],
    }], 1.0)
    with wave.open(str(output), "rb") as source:
        values = source.readframes(source.getnframes())
    import array
    samples = array.array("h")
    samples.frombytes(values)
    assert samples[0] == 0
    assert abs(samples[int(0.5 * sfx.RATE)]) > abs(samples[int(0.05 * sfx.RATE)])
    assert abs(samples[-1]) <= 2


def test_av_sync_report_passes_for_aligned_streams(tmp_path, monkeypatch):
    media = tmp_path / "render.mp4"
    media.write_bytes(b"fixture")
    payload = {"streams": [
        {"codec_type": "video", "duration": "5.0", "start_time": "0.0"},
        {"codec_type": "audio", "duration": "5.04", "start_time": "0.02"},
    ]}
    class Result:
        stdout = json.dumps(payload)
    monkeypatch.setattr(audio_qa.subprocess, "run", lambda *args, **kwargs: Result())
    report = audio_qa.audit_av_sync(media, tolerance_seconds=0.12)
    assert report["passed"] is True
    assert report["start_offset_seconds"] == 0.02
    assert report["duration_drift_seconds"] == 0.04


def test_av_sync_report_rejects_duration_drift(tmp_path, monkeypatch):
    media = tmp_path / "render.mp4"
    media.write_bytes(b"fixture")
    payload = {"streams": [
        {"codec_type": "video", "duration": "5.0"},
        {"codec_type": "audio", "duration": "5.5"},
    ]}
    class Result:
        stdout = json.dumps(payload)
    monkeypatch.setattr(audio_qa.subprocess, "run", lambda *args, **kwargs: Result())
    report = audio_qa.audit_av_sync(media, tolerance_seconds=0.12)
    assert report["passed"] is False
    assert "duration drift" in report["errors"][0]
