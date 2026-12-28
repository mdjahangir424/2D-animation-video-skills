import hashlib
import json
import math
import subprocess
import wave

from human_voice_evaluation import _audio_identity_diagnostics, evaluate_human_voice


def _write_tone(path, frequency, duration_seconds=1.0):
    with wave.open(str(path), "wb") as wav:
        wav.setnchannels(1)
        wav.setsampwidth(2)
        wav.setframerate(16000)
        frames = bytearray()
        for index in range(round(16000 * duration_seconds)):
            sample = int(12000 * math.sin(2 * math.pi * frequency * index / 16000))
            frames.extend(sample.to_bytes(2, byteorder="little", signed=True))
        wav.writeframes(bytes(frames))


def _make_video(path, audio_path):
    subprocess.run([
        "ffmpeg", "-v", "error", "-y",
        "-f", "lavfi", "-i", "color=c=black:s=160x120:r=10:d=1",
        "-i", str(audio_path), "-shortest", "-c:v", "mpeg4",
        "-c:a", "aac", "-b:a", "128k", str(path),
    ], check=True, capture_output=True)


def _fixture(tmp_path):
    audio = tmp_path / "human.wav"
    _write_tone(audio, 440)
    digest = hashlib.sha256(audio.read_bytes()).hexdigest()
    transcript = "আমি ভালো আছি"
    phones = [
        {"id": "p1", "phoneme": "a", "start": 0.0, "end": 0.4,
         "speaker_id": "speaker-1", "word_id": "w1"},
        {"id": "p2", "phoneme": "m", "start": 0.4, "end": 0.8,
         "speaker_id": "speaker-1", "word_id": "w1"},
    ]
    manifest = {
        "dataset_id": "synthetic-test-only",
        "license": {"name": "test fixture", "permission_basis": "written_permission",
                    "attribution": "synthetic fixture"},
        "privacy": {"consent_status": "granted", "pii_reviewed": True,
                    "permitted_uses": ["alignment_evaluation"]},
        "transcript": {"language": "bn", "text": transcript, "verified": True},
        "annotation": {"status": "approved", "annotator_id": "annotator",
                       "reviewer_id": "reviewer", "reviewed_at": "2026-01-01T00:00:00Z"},
        "recording": {"audio_file": "human.wav", "sha256": digest,
                      "duration_seconds": 1.0, "sample_rate_hz": 16000, "channels": 1},
        "reference": {
            "words": [{"id": "w1", "word": "আমি", "start": 0.0, "end": 1.0,
                       "speaker_id": "speaker-1"}],
            "phonemes": phones,
        },
        "scene_binding": {
            "character_name": "রহিম", "speaker_id": "speaker-1",
            "timeline_source": "reviewed_human_reference",
            "transcript_sha256": hashlib.sha256(transcript.encode()).hexdigest(),
        },
    }
    scene = {
        "audio": "human.wav",
        "scenes": [
            {"duration": 0.5, "objects": [{
                "type": "person", "name": "রহিম", "character_id": "রহিম",
                "speaker_id": "speaker-1", "speaking": [[0.0, 0.5]],
            }]},
            {"duration": 0.5, "objects": [{
                "type": "person", "name": "রহিম", "character_id": "রহিম",
                "speaker_id": "speaker-1", "speaking": [[0.0, 0.5]],
            }]},
        ],
    }
    scene_path = tmp_path / "scene.json"
    scene_path.write_text(json.dumps(scene, ensure_ascii=False), encoding="utf-8")
    return manifest, scene_path


def test_valid_local_human_reference_is_covered_by_real_scene_speaking_intervals(tmp_path):
    manifest, scene = _fixture(tmp_path)
    result = evaluate_human_voice(manifest, tmp_path, scene)
    assert result["result"] == "PASS"
    assert result["scene_binding"]["coverage"] == 1.0
    assert result["scene_binding"]["claim"].startswith("coarse speaker/dialogue timing")


def test_rejects_missing_consent(tmp_path):
    manifest, scene = _fixture(tmp_path)
    manifest["privacy"]["consent_status"] = "unknown"
    result = evaluate_human_voice(manifest, tmp_path, scene)
    assert result["result"] == "FAIL"
    assert any("consent" in error.lower() for error in result["errors"])


def test_rejects_scene_audio_substitution(tmp_path):
    manifest, scene = _fixture(tmp_path)
    config = json.loads(scene.read_text(encoding="utf-8"))
    config["audio"] = "other.wav"
    scene.write_text(json.dumps(config, ensure_ascii=False), encoding="utf-8")
    result = evaluate_human_voice(manifest, tmp_path, scene)
    assert result["result"] == "FAIL"
    assert any("does not resolve" in error for error in result["errors"])


def test_rejects_reviewed_phone_outside_character_speaking_interval(tmp_path):
    manifest, scene = _fixture(tmp_path)
    config = json.loads(scene.read_text(encoding="utf-8"))
    config["scenes"][0]["objects"][0]["speaking"] = [[0.0, 0.2]]
    scene.write_text(json.dumps(config, ensure_ascii=False), encoding="utf-8")
    result = evaluate_human_voice(manifest, tmp_path, scene)
    assert result["result"] == "FAIL"
    assert any("fall outside" in error for error in result["errors"])


def test_rejects_transcript_hash_mismatch(tmp_path):
    manifest, scene = _fixture(tmp_path)
    manifest["scene_binding"]["transcript_sha256"] = "0" * 64
    result = evaluate_human_voice(manifest, tmp_path, scene)
    assert result["result"] == "FAIL"
    assert any("transcript SHA-256" in error for error in result["errors"])



def test_video_audio_must_match_consented_human_recording(tmp_path):
    manifest, scene = _fixture(tmp_path)
    video = tmp_path / "matching.mp4"
    _make_video(video, tmp_path / "human.wav")
    result = _audio_identity_diagnostics(tmp_path / "human.wav", video)
    assert result["correlation"] >= 0.90


def test_rejects_video_with_substituted_audio_track(tmp_path):
    manifest, scene = _fixture(tmp_path)
    substitute = tmp_path / "substitute.wav"
    _write_tone(substitute, 880)
    video = tmp_path / "substituted.mp4"
    _make_video(video, substitute)
    result = evaluate_human_voice(manifest, tmp_path, scene, video_path=video)
    assert result["result"] == "FAIL"
    assert any("does not match the consented recording" in error for error in result["errors"])



def test_rejects_truncated_video_audio_track(tmp_path):
    manifest, scene = _fixture(tmp_path)
    truncated = tmp_path / "truncated.wav"
    _write_tone(truncated, 440, duration_seconds=0.75)
    video = tmp_path / "truncated.mp4"
    _make_video(video, truncated)
    result = evaluate_human_voice(manifest, tmp_path, scene, video_path=video)
    assert result["result"] == "FAIL"
    assert any("duration differs" in error.lower() for error in result["errors"])


def test_rejects_silent_video_audio_track(tmp_path):
    manifest, scene = _fixture(tmp_path)
    silent = tmp_path / "silent.wav"
    _write_tone(silent, 0)
    video = tmp_path / "silent.mp4"
    _make_video(video, silent)
    try:
        _audio_identity_diagnostics(tmp_path / "human.wav", video)
    except ValueError as exc:
        assert "non-silent" in str(exc).lower()
    else:
        raise AssertionError("silent rendered audio must be rejected")


def test_rejects_video_without_audio_stream(tmp_path):
    video = tmp_path / "no-audio.mp4"
    subprocess.run([
        "ffmpeg", "-v", "error", "-y",
        "-f", "lavfi", "-i", "color=c=black:s=160x120:r=10:d=1",
        "-an", "-c:v", "mpeg4", str(video),
    ], check=True, capture_output=True)
    try:
        _audio_identity_diagnostics(tmp_path / "human.wav", video)
    except subprocess.CalledProcessError:
        pass
    else:
        raise AssertionError("video without an audio stream must be rejected")
