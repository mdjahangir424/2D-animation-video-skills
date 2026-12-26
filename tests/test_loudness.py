import shutil
import subprocess

import pytest

import render

pytestmark = pytest.mark.skipif(not shutil.which("ffmpeg"), reason="FFmpeg is required")


def tone(path, volume):
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i", "sine=frequency=440:duration=3",
                    "-af", f"volume={volume}dB", str(path)], check=True)


def test_quiet_narration_is_raised_to_online_level(tmp_path):
    voice, video, out = tmp_path / "voice.wav", tmp_path / "video.mp4", tmp_path / "out.mp4"
    tone(voice, -5)  # lavfi sine is -18 dBFS peak, so this is about -26 LUFS
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i", "color=size=64x64:duration=3",
                    "-pix_fmt", "yuv420p", str(video)], check=True)
    render.mux_audio(video, {"audio": str(voice)}, 3.0, out)
    assert abs(render.loudness_gain(out)) < 1.5


def test_gain_is_capped_and_silence_is_left_alone(tmp_path):
    faint, silent = tmp_path / "faint.wav", tmp_path / "silent.wav"
    tone(faint, -25)
    tone(silent, -100)
    assert render.loudness_gain(faint) == render.MAX_GAIN_DB
    assert render.loudness_gain(silent) == 0.0
