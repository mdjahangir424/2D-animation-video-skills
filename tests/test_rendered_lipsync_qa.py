import math
import subprocess
import wave

from PIL import Image, ImageDraw

from rendered_lipsync_qa import (
    _best_alignment, _mouth_pixel_ratio, analyze_rendered_lipsync,
)


def _fixture_video(tmp_path):
    width, height, fps, duration = 128, 128, 12, 2
    raw_video = tmp_path / "frames.rgb"
    wav_path = tmp_path / "voice.wav"
    mp4_path = tmp_path / "sample.mp4"
    frame_bytes = bytearray()
    amplitudes = []
    for frame_index in range(fps * duration):
        active = (frame_index // 3) % 2 == 1
        amplitude = 0.8 if active else 0.03
        amplitudes.append(amplitude)
        image = Image.new("RGB", (width, height), "#86A8C8")
        draw = ImageDraw.Draw(image)
        mouth_height = 6 if active else 1
        draw.ellipse((56, 45 - mouth_height, 72, 45 + mouth_height),
                     fill="#7E2036")
        frame_bytes.extend(image.tobytes())
    raw_video.write_bytes(frame_bytes)

    sample_rate = 8000
    with wave.open(str(wav_path), "wb") as wav:
        wav.setnchannels(1)
        wav.setsampwidth(2)
        wav.setframerate(sample_rate)
        samples = bytearray()
        for index in range(sample_rate * duration):
            frame = min(fps * duration - 1, int(index * fps / sample_rate))
            value = int(12000 * amplitudes[frame] * math.sin(2 * math.pi * 440 * index / sample_rate))
            samples.extend(value.to_bytes(2, "little", signed=True))
        wav.writeframes(samples)

    subprocess.run([
        "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
        "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{width}x{height}",
        "-r", str(fps), "-i", str(raw_video), "-i", str(wav_path),
        "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac",
        "-shortest", str(mp4_path),
    ], check=True)
    return mp4_path


def _story():
    return {
        "fps": 12,
        "scenes": [{
            "duration": 2,
            "objects": [{
                "type": "person", "name": "Test", "speaker_id": "test",
                "preset": "boy", "x": 64, "y": 120, "size": 100,
                "head": 0.205, "lip_sync": True, "speaking": [[0, 2]],
            }],
        }],
    }


def test_decoded_mouth_pixels_are_compared_to_decoded_audio(tmp_path):
    video = _fixture_video(tmp_path)
    report = analyze_rendered_lipsync(video, _story(), min_samples=12)
    assert report["result"] in ("PASS", "PASS_WITH_LIMITATION"), report["errors"]
    assert report["method"] == "decoded_mouth_roi_color_activity_vs_decoded_audio_rms"
    character = report["characters"][0]
    assert character["sample_count"] >= 12
    assert character["best_alignment"] is not None
    assert character["best_alignment"]["correlation"] > 0.75
    assert character["mouth_activity_range"] > 0


def test_mouth_pixel_mask_ignores_plain_background():
    image = Image.new("RGB", (20, 20), "#86A8C8")
    assert _mouth_pixel_ratio(image) == 0


def test_alignment_reports_insufficient_variation():
    assert _best_alignment([0.1] * 12, [0.2] * 12, 2) is None


def test_missing_video_returns_failure(tmp_path):
    report = analyze_rendered_lipsync(tmp_path / "missing.mp4", _story())
    assert report["result"] == "FAIL"
    assert "Video file does not exist." in report["errors"]


def test_story_without_scenes_is_rejected(tmp_path):
    report = analyze_rendered_lipsync(tmp_path / "missing.mp4", {"fps": 12})
    assert report["result"] == "FAIL"
    assert "Story config must contain a scenes array." in report["errors"]
