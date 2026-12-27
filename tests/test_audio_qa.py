import subprocess

from audio_qa import audit_audio


def _make_audio(path, source, duration=2):
    subprocess.run([
        "ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i",
        f"{source}:duration={duration}", "-c:a", "pcm_s16le", str(path),
    ], check=True)
    return path


def test_audit_measures_tone_and_reports_loudness(tmp_path):
    audio = _make_audio(tmp_path / "tone.wav", "sine=frequency=440:sample_rate=44100")
    report = audit_audio(audio)
    assert report["passed"], report["errors"]
    assert report["audio"]["sample_rate"] == 44100
    assert report["measurements"]["integrated_loudness_lufs"] is not None
    assert report["measurements"]["true_peak_dbfs"] is not None


def test_audit_detects_silence(tmp_path):
    audio = _make_audio(tmp_path / "silence.wav", "anullsrc=r=44100:cl=mono")
    report = audit_audio(audio)
    assert report["passed"], report["errors"]
    assert report["silence"]
    assert any("effectively silent" in warning for warning in report["warnings"])


def test_audit_reports_missing_file():
    report = audit_audio("missing-audio-file.wav")
    assert not report["passed"]
    assert "Audio file does not exist." in report["errors"]


def test_audit_rejects_media_without_audio(tmp_path):
    video = tmp_path / "silent-video.mp4"
    subprocess.run([
        "ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i",
        "color=c=black:s=160x90:r=24:d=1", "-c:v", "libx264",
        "-pix_fmt", "yuv420p", str(video),
    ], check=True)
    report = audit_audio(video)
    assert not report["passed"]
    assert "No audio stream found." in report["errors"]


def test_audit_flags_high_quiet_window_noise_risk(tmp_path):
    audio = _make_audio(tmp_path / "noise.wav", "anoisesrc=color=white:amplitude=0.03:sample_rate=44100")
    report = audit_audio(audio, noise_threshold_dbfs=-100.0)
    assert report["passed"], report["errors"]
    assert report["measurements"]["quiet_window_rms_dbfs_p10"] is not None
    assert any("background-noise review threshold" in warning for warning in report["warnings"])
