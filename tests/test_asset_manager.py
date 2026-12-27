"""Tests for portable asset packaging and safe relinking."""
import hashlib
import io
import json
import zipfile

import pytest

import asset_manager


def project(audio="voice.wav"):
    return {
        "width": 640, "height": 360, "fps": 24, "audio": audio,
        "scenes": [{"duration": 2, "environment": "village",
                    "objects": [{"type": "image", "src": "images/house.png"}]}],
    }


def test_create_and_load_bundle_round_trip(tmp_path):
    (tmp_path / "voice.wav").write_bytes(b"voice-data")
    (tmp_path / "images").mkdir()
    (tmp_path / "images" / "house.png").write_bytes(b"image-data")
    payload = asset_manager.create_bundle(project(), "story.mp4", tmp_path)
    restored, filename = asset_manager.load_bundle(payload, tmp_path / "restored")
    assert filename == "story.mp4"
    assert (tmp_path / "restored" / "assets").is_dir()
    assert (tmp_path / "restored" / "assets").exists()
    assert (tmp_path / "restored" / "assets" / next(
        p.name for p in (tmp_path / "restored" / "assets").iterdir()
        if p.read_bytes() == b"voice-data"
    )).read_bytes() == b"voice-data"
    assert (tmp_path / "restored" / "assets" / next(
        p.name for p in (tmp_path / "restored" / "assets").iterdir()
        if p.read_bytes() == b"image-data"
    )).read_bytes() == b"image-data"
    assert (tmp_path / "restored" / "assets" / restored["audio"].split("/")[-1]).is_file()
    assert (tmp_path / "restored" / "assets" / restored["scenes"][0]["objects"][0]["src"].split("/")[-1]).is_file()


def test_inspect_assets_reports_missing_and_remote(tmp_path):
    (tmp_path / "voice.wav").write_bytes(b"voice")
    cfg = project()
    cfg["music"] = "https://example.com/music.mp3"
    report = asset_manager.inspect_assets(cfg, tmp_path)
    assert len(report["available"]) == 1
    assert len(report["missing"]) == 1
    assert report["remote"][0]["path"] == "https://example.com/music.mp3"


def test_create_bundle_fails_for_missing_local_asset(tmp_path):
    with pytest.raises(ValueError, match="Missing media"):
        asset_manager.create_bundle(project(), "story.mp4", tmp_path)


def test_load_bundle_rejects_path_traversal(tmp_path):
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        archive.writestr("project.json", b"{}")
        archive.writestr("../escape.txt", b"bad")
    with pytest.raises(ValueError, match="unsafe path"):
        asset_manager.load_bundle(buffer.getvalue(), tmp_path)


def test_load_bundle_checks_asset_checksum(tmp_path):
    cfg = project(audio="assets/1234567890abcdef_voice.wav")
    from project_store import dumps
    project_payload = dumps(cfg, "story.mp4")
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        archive.writestr("project.json", project_payload)
        archive.writestr("assets/1234567890abcdef_voice.wav", b"tampered")
        archive.writestr("asset_manifest.json", json.dumps({
            "format": "2d-animation-studio-assets", "version": 1,
            "assets": [{"path": "assets/1234567890abcdef_voice.wav",
                        "sha256": hashlib.sha256(b"original").hexdigest(), "size": 8}],
        }))
    with pytest.raises(ValueError, match="integrity"):
        asset_manager.load_bundle(buffer.getvalue(), tmp_path)


def test_relink_reference_updates_exact_media_slot(tmp_path):
    media = tmp_path / "replacement.wav"
    media.write_bytes(b"replacement")
    cfg = project()
    assert asset_manager.relink_reference(cfg, "audio", media)
    assert cfg["audio"] == str(media.resolve())
    assert not asset_manager.relink_reference(cfg, "unknown", media)


def test_duplicate_assets_are_stored_once(tmp_path):
    (tmp_path / "one.wav").write_bytes(b"same")
    (tmp_path / "two.wav").write_bytes(b"same")
    (tmp_path / "images").mkdir()
    (tmp_path / "images" / "house.png").write_bytes(b"scene-image")
    cfg = project("one.wav")
    cfg["music"] = "two.wav"
    payload = asset_manager.create_bundle(cfg, "story.mp4", tmp_path)
    with zipfile.ZipFile(io.BytesIO(payload)) as archive:
        asset_files = [name for name in archive.namelist() if name.startswith("assets/")]
        bundled = json.loads(archive.read("project.json"))
    assert len(asset_files) == 2  # one shared WAV plus the distinct scene image
    # project.json wraps the scene config in its versioned "config" field.
    assert bundled["config"]["audio"] == bundled["config"]["music"]
