import subprocess

import pytest

from media_qa import audit_media


@pytest.fixture
def av_video(tmp_path):
    output = tmp_path / "sample.mp4"
    subprocess.run([
        "ffmpeg", "-y", "-v", "error",
        "-f", "lavfi", "-i", "color=c=blue:s=160x90:r=24:d=1.5",
        "-f", "lavfi", "-i", "sine=frequency=440:sample_rate=44100:duration=1.5",
        "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac",
        "-shortest", str(output),
    ], check=True)
    return output


def test_audit_accepts_valid_audio_video_and_decodes_frames(av_video):
    report = audit_media(av_video, require_audio=True)
    assert report["passed"], report["errors"]
    assert report["video"]["width"] == 160
    assert report["audio"]["sample_rate"] == "44100"
    assert report["decode_check"] == "passed"
    assert report["av_start_offset"] <= 0.25


def test_audit_warns_but_accepts_silent_video(tmp_path):
    output = tmp_path / "silent.mp4"
    subprocess.run([
        "ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i",
        "color=c=black:s=160x90:r=24:d=1", "-c:v", "libx264",
        "-pix_fmt", "yuv420p", str(output),
    ], check=True)
    report = audit_media(output)
    assert report["passed"], report["errors"]
    assert any("No audio stream" in warning for warning in report["warnings"])


def test_audit_rejects_missing_audio_when_required(tmp_path):
    output = tmp_path / "silent.mp4"
    subprocess.run([
        "ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i",
        "color=c=black:s=160x90:r=24:d=1", "-c:v", "libx264",
        "-pix_fmt", "yuv420p", str(output),
    ], check=True)
    report = audit_media(output, require_audio=True)
    assert not report["passed"]
    assert any("Audio stream is required" in error for error in report["errors"])


def test_audit_reports_missing_file():
    report = audit_media("this-file-does-not-exist.mp4")
    assert not report["passed"]
    assert "Output file does not exist." in report["errors"]
