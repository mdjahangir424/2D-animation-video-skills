import subprocess

from PIL import Image

from visual_regression_compare import compare_video_regression


def _make_video(path, source, duration=3):
    if source == "testsrc":
        lavfi = f"testsrc=size=160x90:rate=2:duration={duration}"
    else:
        lavfi = f"{source}:size=160x90:rate=2:duration={duration}"
    subprocess.run([
        "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
        "-f", "lavfi", "-i", lavfi, "-c:v", "libx264",
        "-pix_fmt", "yuv420p", str(path),
    ], check=True)
    return path


def test_identical_render_passes_and_writes_comparison_sheet(tmp_path):
    reference = _make_video(tmp_path / "reference.mp4", "testsrc")
    candidate = _make_video(tmp_path / "candidate.mp4", "testsrc")
    sheet = tmp_path / "comparison.png"
    report = compare_video_regression(
        reference, candidate, sample_interval=1, contact_sheet=sheet
    )
    assert report["passed"], report["errors"]
    assert report["compared_frame_count"] >= 2
    assert not report["regressed_frames"]
    assert sheet.is_file()
    with Image.open(sheet) as image:
        assert image.width >= 640


def test_changed_render_is_flagged_as_visual_regression(tmp_path):
    reference = _make_video(tmp_path / "reference.mp4", "color=c=black")
    candidate = _make_video(tmp_path / "candidate.mp4", "color=c=white")
    report = compare_video_regression(
        reference, candidate, mean_error_threshold=2, changed_pixel_threshold=0.01
    )
    assert not report["passed"]
    assert report["regressed_frames"]
    assert any("Visual differences" in warning for warning in report["warnings"])


def test_compare_rejects_different_sample_counts(tmp_path):
    reference = _make_video(tmp_path / "reference.mp4", "color=c=black", duration=2)
    candidate = _make_video(tmp_path / "candidate.mp4", "color=c=black", duration=4)
    report = compare_video_regression(reference, candidate)
    assert not report["passed"]
    assert any("Sample count differs" in error for error in report["errors"])


def test_compare_handles_missing_and_invalid_inputs(tmp_path):
    missing = compare_video_regression(tmp_path / "missing.mp4", tmp_path / "also-missing.mp4")
    assert not missing["passed"]
    assert len(missing["errors"]) == 2

    invalid = compare_video_regression(
        tmp_path / "missing.mp4", tmp_path / "also-missing.mp4", sample_interval=0
    )
    assert not invalid["passed"]
    assert "Invalid visual regression configuration." in invalid["errors"]
