import subprocess

from PIL import Image

from visual_quality_qa import audit_visual_quality


def _make_video(path, source, duration=4):
    if source == "testsrc":
        lavfi_source = f"testsrc=size=160x90:rate=2:duration={duration}"
    else:
        lavfi_source = f"{source}:size=160x90:rate=2:duration={duration}"
    subprocess.run([
        "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
        "-f", "lavfi", "-i", lavfi_source,
        "-c:v", "libx264", "-pix_fmt", "yuv420p", str(path),
    ], check=True)
    return path


def test_visual_audit_samples_frames_and_writes_contact_sheet(tmp_path):
    video = _make_video(tmp_path / "moving.mp4", "testsrc")
    sheet = tmp_path / "visual-sheet.png"
    report = audit_visual_quality(video, sample_interval=1, contact_sheet=sheet)
    assert report["passed"], report["errors"]
    assert report["sampled_frame_count"] >= 3
    assert report["frames"][0]["mean_luma"] > 0
    assert sheet.is_file()
    with Image.open(sheet) as image:
        assert image.width >= 320


def test_visual_audit_flags_near_black_frames_as_review_warnings(tmp_path):
    video = _make_video(tmp_path / "black.mp4", "color=c=black", duration=3)
    report = audit_visual_quality(video)
    assert report["passed"]
    assert report["black_frame_samples"]
    assert any("Near-black" in item for item in report["warnings"])


def test_visual_audit_detects_repeated_static_frames(tmp_path):
    video = _make_video(tmp_path / "still.mp4", "color=c=blue", duration=4)
    report = audit_visual_quality(video, frozen_run_threshold=3)
    assert report["passed"]
    assert report["frozen_runs"]
    assert any("identical" in item for item in report["warnings"])


def test_visual_audit_handles_missing_and_invalid_inputs(tmp_path):
    missing = audit_visual_quality(tmp_path / "missing.mp4")
    assert not missing["passed"]
    assert "Video file does not exist." in missing["errors"]

    invalid = audit_visual_quality(tmp_path / "missing.mp4", sample_interval=0)
    assert not invalid["passed"]
    assert "Invalid visual QA sampling configuration." in invalid["errors"]
