import math
import subprocess
import wave

from PIL import Image, ImageDraw

from rendered_lipsync_qa import (
    _best_alignment, _mouth_pixel_ratio, _pixel_visibility_ratio, _mouth_roi, _occlusion_visibility, analyze_rendered_lipsync,
    _speech_activity_diagnostics, _mouth_motion_stability_diagnostics,
    _turn_taking_diagnostics, _phoneme_activity_diagnostics,
    _turn_taking_threshold_sensitivity,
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
        draw.ellipse((50, 37, 78, 53), fill="#F1C29B")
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
    assert character["occlusion"]["pixel_visibility_method"] == (
        "renderer_skin_and_mouth_palette_coverage_normalized_to_scene_peak"
    )
    assert character["occlusion"]["minimum_geometric_visibility"] == 1.0
    assert character["occlusion"]["minimum_visibility"] > 0.9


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



def test_camera_pan_and_zoom_are_applied_to_mouth_roi():
    actor = {"type": "person", "preset": "boy", "x": 64, "y": 120,
             "size": 100, "head": 0.205, "view": "front"}
    scene = {"duration": 2, "pan": {"from": 0, "to": 20, "start": 0, "end": 2},
             "camera": {"from": {"x": 0, "y": 0, "zoom": 1},
                        "to": {"x": 10, "y": 0, "zoom": 2},
                        "start": 0, "end": 2}}
    plain = _mouth_roi(actor, (128, 128))
    projected = _mouth_roi(actor, (128, 128), scene, 1.0)
    assert plain is not None and projected is not None
    plain_center = (plain[0] + plain[2]) / 2
    projected_center = (projected[0] + projected[2]) / 2
    assert projected_center != plain_center
    assert projected[2] - projected[0] > plain[2] - plain[0]


def test_profile_view_projects_mouth_to_facing_side():
    actor = {"type": "person", "preset": "boy", "x": 64, "y": 120,
             "size": 100, "head": 0.205, "view": "side", "facing": 1}
    front = dict(actor, view="front")
    profile_roi = _mouth_roi(actor, (128, 128))
    front_roi = _mouth_roi(front, (128, 128))
    assert profile_roi is not None and front_roi is not None
    assert (profile_roi[0] + profile_roi[2]) > (front_roi[0] + front_roi[2]) / 2


def test_head_nod_moves_mouth_roi_with_rendered_head():
    actor = {"type": "person", "preset": "boy", "x": 64, "y": 120,
             "size": 100, "head": 0.205,
             "actions": [{"at": 0, "head_nod": 0.15, "duration": 1.0}]}
    neutral = _mouth_roi({"type": "person", "preset": "boy", "x": 64, "y": 120,
                          "size": 100, "head": 0.205}, (128, 128))
    nodded = _mouth_roi(actor, (128, 128), {"duration": 2}, 0.5)
    assert neutral is not None and nodded is not None
    neutral_y = (neutral[1] + neutral[3]) / 2
    nodded_y = (nodded[1] + nodded[3]) / 2
    assert nodded_y > neutral_y


def test_profile_lean_and_facing_mirror_are_projected():
    base = {"type": "person", "preset": "boy", "x": 64, "y": 120,
            "size": 100, "head": 0.205, "view": "side", "facing": 1,
            "walk": True, "body_lean": 0.15}
    right = _mouth_roi(base, (128, 128))
    left = _mouth_roi(dict(base, facing=-1), (128, 128))
    assert right is not None and left is not None
    assert (right[0] + right[2]) / 2 > 64
    assert (left[0] + left[2]) / 2 < 64


def test_occlusion_visibility_detects_later_foreground_character():
    speaker = {"type": "person", "name": "Speaker", "x": 64, "y": 120, "size": 100}
    foreground = {"type": "person", "name": "Foreground", "x": 64, "y": 120, "size": 100}
    scene = {"duration": 2, "objects": [speaker, foreground]}
    roi = _mouth_roi(speaker, (128, 128))
    result = _occlusion_visibility(scene, 0, 0.5, (128, 128), roi)
    assert result["visibility"] < 0.5
    assert "Foreground" in result["occluders"]


def test_occlusion_visibility_ignores_objects_behind_speaker():
    behind = {"type": "person", "name": "Behind", "x": 64, "y": 120, "size": 100}
    speaker = {"type": "person", "name": "Speaker", "x": 64, "y": 120, "size": 100}
    scene = {"duration": 2, "objects": [behind, speaker]}
    roi = _mouth_roi(speaker, (128, 128))
    result = _occlusion_visibility(scene, 1, 0.5, (128, 128), roi)
    assert result["visibility"] == 1.0
    assert result["occluders"] == []


def test_occlusion_visibility_ignores_non_overlapping_foreground_object():
    speaker = {"type": "person", "name": "Speaker", "x": 30, "y": 120, "size": 40}
    foreground = {"type": "person", "name": "FarAway", "x": 115, "y": 120, "size": 40}
    scene = {"duration": 2, "objects": [speaker, foreground]}
    roi = _mouth_roi(speaker, (160, 128))
    result = _occlusion_visibility(scene, 0, 0.5, (160, 128), roi)
    assert result["visibility"] == 1.0


def test_occlusion_visibility_reports_unmodelled_text_overlay():
    speaker = {"type": "person", "name": "Speaker", "x": 64, "y": 120, "size": 100}
    title = {"type": "text", "name": "Title", "x": 64, "y": 110, "text": "Title"}
    scene = {"duration": 2, "objects": [speaker, title]}
    roi = _mouth_roi(speaker, (128, 128))
    result = _occlusion_visibility(scene, 0, 0.5, (128, 128), roi)
    assert result["unmodelled"] == []
    assert "Title" in result["occluders"]


def test_analyzer_reports_occlusion_visibility_summary(tmp_path):
    video = _fixture_video(tmp_path)
    report = analyze_rendered_lipsync(video, _story(), min_samples=12)
    occlusion = report["characters"][0]["occlusion"]
    assert occlusion["sample_count"] >= 12
    assert occlusion["minimum_visibility"] >= 0.95
    assert occlusion["excluded_samples"] == 0


def test_occlusion_visibility_reports_title_even_when_listed_before_speaker():
    title = {"type": "text", "name": "Title", "x": 64, "y": 45, "text": "Title"}
    speaker = {"type": "person", "name": "Speaker", "x": 64, "y": 120, "size": 100}
    scene = {"duration": 2, "objects": [title, speaker]}
    roi = _mouth_roi(speaker, (128, 128))
    result = _occlusion_visibility(scene, 1, 0.5, (128, 128), roi)
    assert result["unmodelled"] == []
    assert "Title" in result["occluders"]


def test_active_shot_uses_renderer_camera_compositing_rule():
    actor = {"type": "person", "name": "A", "preset": "boy", "x": 64, "y": 120,
             "size": 100, "head": 0.205}
    shot_only = {"duration": 2, "objects": [actor],
                 "shots": [{"at": 0, "shot": "closeup", "target": "A"}]}
    shot_and_camera = {**shot_only, "camera": {
        "from": {"x": 0, "y": 0, "zoom": 1},
        "to": {"x": 12, "y": 5, "zoom": 2}, "start": 0, "end": 2}}
    expected = _mouth_roi(actor, (128, 128), shot_only, 0.5)
    actual = _mouth_roi(actor, (128, 128), shot_and_camera, 0.5)
    assert actual == expected


def test_analyzer_keeps_visibility_report_when_mouth_is_fully_occluded(tmp_path):
    video = _fixture_video(tmp_path)
    story = _story()
    story["scenes"][0]["objects"].append({
        "type": "person", "name": "Foreground", "preset": "boy",
        "x": 64, "y": 120, "size": 100,
    })
    report = analyze_rendered_lipsync(video, story, min_samples=12)
    assert report["result"] == "PASS_WITH_LIMITATION"
    character = report["characters"][0]
    assert character["status"] == "OCCLUDED_OR_INSUFFICIENT_VISIBLE_ROI"
    assert character["occlusion"]["minimum_visibility"] < 0.35
    assert character["occlusion"]["excluded_samples"] > 0
    assert "Foreground" in character["occlusion"]["occluders"]


def test_later_text_overlay_is_masked_even_when_listed_before_speaker():
    title = {"type": "text", "name": "Title", "x": 64, "y": 46,
             "text": "Title", "size": 30}
    speaker = {"type": "person", "name": "Speaker", "x": 64, "y": 120, "size": 100}
    scene = {"duration": 2, "objects": [title, speaker]}
    roi = _mouth_roi(speaker, (128, 128))
    result = _occlusion_visibility(scene, 1, 0.5, (128, 128), roi)
    assert result["visibility"] < 1.0
    assert "Title" in result["occluders"]
    assert result["unmodelled"] == []


def test_active_speech_bubble_masks_mouth_roi():
    speaker = {"type": "person", "name": "Speaker", "x": 64, "y": 120, "size": 100}
    bubble = {"type": "bubble", "name": "Speech", "x": 64, "y": 46,
              "text": "Hello", "size": 24, "show": 0, "hide": 2}
    scene = {"duration": 2, "objects": [speaker, bubble]}
    roi = _mouth_roi(speaker, (128, 128))
    result = _occlusion_visibility(scene, 0, 0.5, (128, 128), roi)
    assert result["visibility"] < 1.0
    assert "Speech" in result["occluders"]


def test_inactive_speech_bubble_does_not_mask_mouth_roi():
    speaker = {"type": "person", "name": "Speaker", "x": 64, "y": 120, "size": 100}
    bubble = {"type": "bubble", "name": "Speech", "x": 64, "y": 46,
              "text": "Hello", "size": 24, "show": 1, "hide": 2}
    scene = {"duration": 2, "objects": [speaker, bubble]}
    roi = _mouth_roi(speaker, (128, 128))
    result = _occlusion_visibility(scene, 0, 0.5, (128, 128), roi)
    assert result["visibility"] == 1.0
    assert "Speech" not in result["occluders"]


def test_active_caption_bar_masks_mouth_roi():
    speaker = {"type": "person", "name": "Speaker", "x": 64, "y": 190, "size": 100}
    scene = {"duration": 2, "objects": [speaker],
             "captions": [{"start": 0, "end": 2, "text": "Hello"}]}
    roi = _mouth_roi(speaker, (128, 128))
    assert roi is not None
    result = _occlusion_visibility(scene, 0, 0.5, (128, 128), roi)
    assert result["visibility"] < 1.0
    assert "active_caption" in result["occluders"]


def test_pixel_visibility_ratio_detects_partial_actor_palette_coverage():
    full = Image.new("RGB", (20, 20), "#F1C29B")
    partial = Image.new("RGB", (20, 20), "#F1C29B")
    draw = ImageDraw.Draw(partial)
    draw.rectangle((0, 0, 9, 19), fill="#86A8C8")
    full_ratio = _pixel_visibility_ratio(full)
    partial_ratio = _pixel_visibility_ratio(partial)
    assert full_ratio == 1.0
    assert 0.45 <= partial_ratio <= 0.55
    assert partial_ratio < full_ratio


def test_pixel_visibility_ratio_recognizes_renderer_mouth_palette():
    mouth = Image.new("RGB", (10, 10), "#7E2036")
    assert _pixel_visibility_ratio(mouth) == 1.0


def test_speech_activity_diagnostics_separates_voiced_and_quiet_windows():
    result = _speech_activity_diagnostics(
        [0.001, 0.025, 0.002, 0.030, 0.001, 0.028, 0.002, 0.026],
        [0.001, 0.12, 0.002, 0.10, 0.001, 0.11, 0.002, 0.13],
    )
    assert result["status"] == "ACTIVITY_CONTRAST_OBSERVED"
    assert result["voiced_sample_count"] == 4
    assert result["quiet_sample_count"] == 4
    assert result["mouth_active_rate_during_voiced_audio"] == 1.0
    assert result["mouth_active_rate_during_quiet_audio"] == 0.0


def test_speech_activity_diagnostics_flags_mouth_motion_during_quiet_audio():
    result = _speech_activity_diagnostics(
        [0.03, 0.03, 0.03, 0.03, 0.03, 0.03],
        [0.10, 0.11, 0.12, 0.001, 0.002, 0.001],
    )
    assert result["status"] == "ACTIVITY_MISMATCH_REVIEW"
    assert result["unnecessary_mouth_activity_rate_during_quiet_audio"] == 1.0


def test_speech_activity_diagnostics_handles_missing_quiet_class():
    result = _speech_activity_diagnostics(
        [0.01, 0.02, 0.03, 0.02], [0.1, 0.2, 0.3, 0.2]
    )
    assert result["status"] == "INSUFFICIENT_QUIET_SAMPLES"
    assert result["quiet_sample_count"] == 0


def test_speech_activity_diagnostics_rejects_invalid_inputs():
    import pytest
    with pytest.raises(ValueError, match="equal lengths"):
        _speech_activity_diagnostics([0.1, 0.2, 0.3], [0.1, 0.2])
    with pytest.raises(ValueError, match="finite and non-negative"):
        _speech_activity_diagnostics([0.1, float("nan"), 0.2], [0.1, 0.2, 0.3])


def test_analyzer_includes_speech_activity_diagnostics(tmp_path):
    video = _fixture_video(tmp_path)
    report = analyze_rendered_lipsync(video, _story(), min_samples=12)
    diagnostics = report["characters"][0]["speech_activity"]
    assert diagnostics["sample_count"] >= 12
    assert diagnostics["voiced_sample_count"] > 0
    assert diagnostics["quiet_sample_count"] > 0



def test_temporal_stability_accepts_normal_open_closed_cycles():
    values = [0.001, 0.001, 0.03, 0.03, 0.001, 0.001, 0.03, 0.03,
              0.001, 0.001, 0.03, 0.03]
    result = _mouth_motion_stability_diagnostics(values)
    assert result["status"] == "TEMPORAL_PATTERN_OBSERVED"
    assert result["transition_count"] == 5
    assert result["longest_open_run_seconds"] < 0.75
    assert result["longest_closed_run_seconds"] < 0.75


def test_temporal_stability_flags_stuck_open_and_stuck_closed():
    opened = _mouth_motion_stability_diagnostics([0.03] * 12)
    closed = _mouth_motion_stability_diagnostics([0.001] * 12)
    assert opened["status"] == "STUCK_OPEN_REVIEW"
    assert closed["status"] == "STUCK_CLOSED_REVIEW"
    assert opened["longest_open_run_seconds"] >= 0.75
    assert closed["longest_closed_run_seconds"] >= 0.75


def test_temporal_stability_flags_rapid_mouth_flicker():
    values = [0.03 if index % 2 else 0.001 for index in range(12)]
    result = _mouth_motion_stability_diagnostics(values)
    assert result["status"] == "RAPID_FLICKER_REVIEW"
    assert result["transition_rate"] == 1.0


def test_temporal_stability_uses_real_sample_timestamps():
    values = [0.001, 0.001, 0.03, 0.03, 0.03, 0.03]
    times = [0.0, 0.1, 0.2, 0.3, 0.4, 0.5]
    result = _mouth_motion_stability_diagnostics(
        values, times, max_stuck_run_seconds=0.35
    )
    assert result["status"] == "STUCK_OPEN_REVIEW"
    assert result["longest_open_run_seconds"] == 0.4


def test_temporal_stability_rejects_invalid_inputs():
    import pytest
    with pytest.raises(ValueError, match="equal lengths"):
        _mouth_motion_stability_diagnostics([0.1, 0.2, 0.3], [0.0, 0.1])
    with pytest.raises(ValueError, match="strictly increasing"):
        _mouth_motion_stability_diagnostics([0.1, 0.2, 0.3], [0.0, 0.1, 0.1])
    with pytest.raises(ValueError, match="finite and non-negative"):
        _mouth_motion_stability_diagnostics([0.1, float("nan"), 0.3])


def test_analyzer_includes_temporal_stability_diagnostics(tmp_path):
    video = _fixture_video(tmp_path)
    report = analyze_rendered_lipsync(video, _story(), min_samples=12)
    diagnostics = report["characters"][0]["temporal_stability"]
    assert diagnostics["sample_count"] >= 12
    assert diagnostics["method"].startswith("thresholded_visibility_normalized")
    assert diagnostics["transition_count"] > 0


def test_turn_taking_accepts_mouth_activity_limited_to_speaking_turns():
    result = _turn_taking_diagnostics([0.03, 0.025, 0.03, 0.028], [0.001, 0.001, 0.002, 0.001])
    assert result["status"] == "TURN_PATTERN_OBSERVED"
    assert result["mouth_active_rate_during_speaking"] == 1.0
    assert result["mouth_active_rate_outside_speaking"] == 0.0


def test_turn_taking_flags_mouth_activity_outside_authored_turn():
    result = _turn_taking_diagnostics([0.03, 0.025, 0.03, 0.028], [0.03, 0.025, 0.03, 0.028])
    assert result["status"] == "OFF_TURN_MOUTH_ACTIVITY_REVIEW"
    assert result["mouth_active_rate_outside_speaking"] == 1.0


def test_turn_taking_reports_missing_or_insufficient_intervals():
    missing = _turn_taking_diagnostics([0.03] * 4, [0.001] * 4, has_speaking_intervals=False)
    insufficient = _turn_taking_diagnostics([0.03] * 4, [0.001] * 2)
    assert missing["status"] == "NO_SPEAKING_INTERVALS"
    assert insufficient["status"] == "INSUFFICIENT_TURN_SAMPLES"


def test_turn_taking_rejects_invalid_samples():
    import pytest
    with pytest.raises(ValueError, match="finite and non-negative"):
        _turn_taking_diagnostics([0.03, float("nan"), 0.02], [0.001] * 3)


def test_analyzer_includes_turn_taking_diagnostics(tmp_path):
    video = _fixture_video(tmp_path)
    story = _story()
    story["scenes"][0]["objects"][0]["speaking"] = [[0, 1]]
    report = analyze_rendered_lipsync(video, story, min_samples=3)
    diagnostics = report["characters"][0]["turn_taking"]
    assert diagnostics["speaking_sample_count"] > 0
    assert diagnostics["non_speaking_sample_count"] > 0
    assert diagnostics["status"] in ("TURN_PATTERN_OBSERVED", "OFF_TURN_MOUTH_ACTIVITY_REVIEW")


def test_phoneme_activity_accepts_open_and_closed_viseme_contrast():
    result = _phoneme_activity_diagnostics(
        [0.03, 0.025, 0.03, 0.028], [0.001, 0.001, 0.002, 0.001]
    )
    assert result["status"] == "PHONEME_ACTIVITY_PATTERN_OBSERVED"
    assert result["mouth_active_rate_during_open_visemes"] == 1.0
    assert result["mouth_active_rate_during_closed_visemes"] == 0.0


def test_phoneme_activity_flags_missing_opening_or_excess_closed_motion():
    no_opening = _phoneme_activity_diagnostics([0.001] * 4, [0.001] * 4)
    excessive_closed = _phoneme_activity_diagnostics([0.03] * 4, [0.03] * 4)
    assert no_opening["status"] == "PHONEME_ACTIVITY_MISMATCH_REVIEW"
    assert excessive_closed["status"] == "PHONEME_ACTIVITY_MISMATCH_REVIEW"


def test_phoneme_activity_reports_missing_or_insufficient_timeline():
    missing = _phoneme_activity_diagnostics([0.03] * 4, [0.001] * 4,
                                             has_phoneme_timeline=False)
    insufficient = _phoneme_activity_diagnostics([0.03] * 4, [0.001] * 2)
    assert missing["status"] == "NO_PHONEME_TIMELINE"
    assert insufficient["status"] == "INSUFFICIENT_PHONEME_SAMPLES"


def test_phoneme_activity_rejects_invalid_samples_and_thresholds():
    import pytest
    with pytest.raises(ValueError, match="finite and non-negative"):
        _phoneme_activity_diagnostics([0.03, float("nan"), 0.02], [0.001] * 3)
    with pytest.raises(ValueError, match="between 0 and 1"):
        _phoneme_activity_diagnostics([0.03] * 3, [0.001] * 3,
                                       max_closed_class_activity_rate=1.5)


def test_analyzer_includes_phoneme_activity_when_timeline_exists(tmp_path):
    video = _fixture_video(tmp_path)
    story = _story()
    story["scenes"][0]["objects"][0]["phonemes"] = [
        {"start": 0.0, "end": 0.5, "phoneme": "a"},
        {"start": 0.5, "end": 1.0, "phoneme": "m"},
        {"start": 1.0, "end": 1.5, "phoneme": "a"},
        {"start": 1.5, "end": 2.0, "phoneme": "sil"},
    ]
    report = analyze_rendered_lipsync(video, story, min_samples=3)
    diagnostics = report["characters"][0]["phoneme_activity"]
    assert diagnostics["expected_open_sample_count"] > 0
    assert diagnostics["expected_closed_sample_count"] > 0
    assert diagnostics["status"] in (
        "PHONEME_ACTIVITY_PATTERN_OBSERVED",
        "PHONEME_ACTIVITY_MISMATCH_REVIEW",
        "INSUFFICIENT_PHONEME_SAMPLES",
    )

def test_viseme_shape_feature_extraction():
    from viseme_shape_qa import mouth_shape_features
    image = Image.new("RGB", (40, 20), "#86A8C8")
    ImageDraw.Draw(image).rectangle((10, 8, 29, 11), fill="#7E2036")
    features = mouth_shape_features(image)
    assert features["width_ratio"] == 0.5
    assert features["height_ratio"] == 0.2


def test_viseme_shape_diagnostics_match_expected_geometry():
    from viseme_shape_qa import viseme_shape_diagnostics, _expected_profile
    width, height = _expected_profile("AA")
    result = viseme_shape_diagnostics([("AA", {"width_ratio": width, "height_ratio": height})] * 4)
    assert result["status"] == "VISEME_SHAPE_PATTERN_OBSERVED"
    assert result["match_rate"] == 1.0


def test_viseme_shape_mismatch_and_missing_timeline():
    from viseme_shape_qa import viseme_shape_diagnostics
    mismatch = viseme_shape_diagnostics([("AA", {"width_ratio": 0.02, "height_ratio": 0.02})] * 4)
    missing = viseme_shape_diagnostics([], has_phoneme_timeline=False)
    assert mismatch["status"] == "VISEME_SHAPE_MISMATCH_REVIEW"
    assert missing["status"] == "NO_PHONEME_TIMELINE"


def test_viseme_shape_rejects_invalid_features():
    import pytest
    from viseme_shape_qa import viseme_shape_diagnostics
    with pytest.raises(ValueError, match="finite and positive"):
        viseme_shape_diagnostics([("O", {"width_ratio": float("nan"), "height_ratio": 0.2})])


def test_turn_taking_threshold_sensitivity_is_robust_for_clear_separation():
    result = _turn_taking_threshold_sensitivity(
        [0.03, 0.03, 0.03, 0.03],
        [0.001, 0.001, 0.001, 0.001],
    )
    assert result["status"] == "THRESHOLD_ROBUST"
    assert result["distinct_classification_count"] == 1
    assert len(result["evaluations"]) == 4


def test_turn_taking_threshold_sensitivity_flags_fragile_classification():
    result = _turn_taking_threshold_sensitivity(
        [0.03, 0.03, 0.03, 0.03],
        [0.001, 0.003, 0.006, 0.012],
    )
    assert result["status"] == "THRESHOLD_SENSITIVE_REVIEW"
    assert result["distinct_classification_count"] == 2


def test_turn_taking_threshold_sensitivity_reports_insufficient_and_invalid_inputs():
    import pytest
    insufficient = _turn_taking_threshold_sensitivity([0.03] * 4, [0.001] * 2)
    assert insufficient["status"] == "INSUFFICIENT_TURN_SAMPLES"
    with pytest.raises(ValueError, match="finite and non-negative"):
        _turn_taking_threshold_sensitivity([0.03, float("nan"), 0.02], [0.001] * 3)
    with pytest.raises(ValueError, match="At least one threshold factor"):
        _turn_taking_threshold_sensitivity([0.03] * 3, [0.001] * 3, threshold_factors=())


def test_analyzer_includes_turn_taking_threshold_sensitivity(tmp_path):
    video = _fixture_video(tmp_path)
    story = _story()
    story["scenes"][0]["objects"][0]["speaking"] = [[0, 1]]
    report = analyze_rendered_lipsync(video, story, min_samples=3)
    sensitivity = report["characters"][0]["turn_taking"]["threshold_sensitivity"]
    assert sensitivity["status"] in ("THRESHOLD_ROBUST", "THRESHOLD_SENSITIVE_REVIEW")
    assert len(sensitivity["evaluations"]) == 4



def test_viseme_transition_detects_geometry_changes():
    from viseme_shape_qa import viseme_transition_diagnostics
    samples = [
        (0.0, "REST", {"width_ratio": .10, "height_ratio": .08}, 1.0),
        (0.1, "AA", {"width_ratio": .30, "height_ratio": .22}, 1.0),
        (0.2, "REST", {"width_ratio": .11, "height_ratio": .08}, 1.0),
        (0.3, "O", {"width_ratio": .24, "height_ratio": .25}, 1.0),
    ]
    result = viseme_transition_diagnostics(samples)
    assert result["status"] == "VISEME_TRANSITION_PATTERN_OBSERVED"
    assert result["candidate_transition_count"] == 3
    assert result["changed_transition_count"] == 3


def test_viseme_transition_excludes_low_visibility_and_large_gaps():
    from viseme_shape_qa import viseme_transition_diagnostics
    samples = [
        (0.0, "REST", {"width_ratio": .1, "height_ratio": .1}, 1),
        (0.1, "AA", {"width_ratio": .3, "height_ratio": .2}, .2),
        (0.2, "AA", {"width_ratio": .1, "height_ratio": .1}, 1),
        (0.8, "O", {"width_ratio": .3, "height_ratio": .2}, 1),
    ]
    result = viseme_transition_diagnostics(samples, min_transitions=1)
    assert result["excluded_low_visibility_count"] == 1
    assert result["excluded_timestamp_gap_count"] == 1
    assert result["status"] == "INSUFFICIENT_VISIBLE_TRANSITIONS"


def test_viseme_transition_handles_missing_timeline_and_shape():
    from viseme_shape_qa import viseme_transition_diagnostics
    assert viseme_transition_diagnostics([], has_phoneme_timeline=False)["status"] == "NO_PHONEME_TIMELINE"
    result = viseme_transition_diagnostics([
        (0, "REST", None, 1), (.1, "AA", None, 1)])
    assert result["status"] == "INSUFFICIENT_VISIBLE_TRANSITIONS"
    assert result["missing_shape_count"] == 1


def test_viseme_transition_rejects_invalid_data():
    import pytest
    from viseme_shape_qa import viseme_transition_diagnostics
    with pytest.raises(ValueError, match="strictly increasing"):
        viseme_transition_diagnostics([
            (.1, "REST", {"width_ratio": .1, "height_ratio": .1}, 1),
            (.1, "AA", {"width_ratio": .2, "height_ratio": .2}, 1)])
    with pytest.raises(ValueError, match="finite and positive"):
        viseme_transition_diagnostics([
            (0, "REST", {"width_ratio": 0, "height_ratio": .1}, 1),
            (.1, "AA", {"width_ratio": .2, "height_ratio": .2}, 1)])


def test_analyzer_includes_viseme_transition_diagnostics(tmp_path):
    video = _fixture_video(tmp_path)
    story = _story()
    story["scenes"][0]["objects"][0]["phonemes"] = [
        {"start": i * .25, "end": (i + 1) * .25,
         "phoneme": "a" if i % 2 == 0 else "m"} for i in range(8)]
    report = analyze_rendered_lipsync(video, story, min_samples=3)
    assert "viseme_transition" in report["characters"][0]
    assert report["characters"][0]["viseme_transition"]["candidate_transition_count"] > 0


def test_viseme_class_diagnostics_breaks_down_shape_accuracy():
    from viseme_shape_qa import viseme_class_diagnostics, _expected_profile
    aa_width, aa_height = _expected_profile("AA")
    rest_width, rest_height = _expected_profile("REST")
    samples = (
        [("AA", {"width_ratio": aa_width, "height_ratio": aa_height})] * 4
        + [("REST", {"width_ratio": rest_width, "height_ratio": rest_height})] * 3
    )
    result = viseme_class_diagnostics(samples)
    assert result["status"] == "VISEME_CLASS_PATTERN_OBSERVED"
    assert result["class_count"] == 2
    assert result["sample_count"] == 7
    assert all(row["match_rate"] == 1.0 for row in result["classes"])


def test_viseme_class_diagnostics_flags_class_specific_mismatch():
    from viseme_shape_qa import viseme_class_diagnostics, _expected_profile
    aa_width, aa_height = _expected_profile("AA")
    result = viseme_class_diagnostics(
        [("AA", {"width_ratio": aa_width, "height_ratio": aa_height})] * 3
        + [("O", {"width_ratio": 0.02, "height_ratio": 0.02})] * 3
    )
    assert result["status"] == "VISEME_CLASS_SHAPE_REVIEW"
    assert next(row for row in result["classes"] if row["viseme"] == "O")["status"] == "VISEME_CLASS_SHAPE_REVIEW"


def test_viseme_class_diagnostics_handles_missing_and_insufficient_data():
    from viseme_shape_qa import viseme_class_diagnostics
    missing = viseme_class_diagnostics([], has_phoneme_timeline=False)
    insufficient = viseme_class_diagnostics([
        ("AA", {"width_ratio": 0.2, "height_ratio": 0.2})
    ])
    assert missing["status"] == "NO_PHONEME_TIMELINE"
    assert insufficient["status"] == "INSUFFICIENT_CLASS_SAMPLES"


def test_viseme_class_diagnostics_rejects_invalid_features():
    import pytest
    from viseme_shape_qa import viseme_class_diagnostics
    with pytest.raises(ValueError, match="finite and positive"):
        viseme_class_diagnostics([("AA", {"width_ratio": float("nan"), "height_ratio": 0.2})])


def test_analyzer_includes_viseme_class_diagnostics(tmp_path):
    video = _fixture_video(tmp_path)
    story = _story()
    story["scenes"][0]["objects"][0]["phonemes"] = [
        {"start": i * .25, "end": (i + 1) * .25,
         "phoneme": "a" if i % 2 == 0 else "m"} for i in range(8)
    ]
    report = analyze_rendered_lipsync(video, story, min_samples=3)
    classes = report["characters"][0]["viseme_classes"]
    assert classes["class_count"] > 0
    assert classes["sample_count"] > 0



def test_viseme_response_timing_observes_immediate_and_delayed_shape_response():
    from viseme_shape_qa import viseme_response_timing_diagnostics, _expected_profile
    rest = _expected_profile("REST")
    aa = _expected_profile("AA")
    result = viseme_response_timing_diagnostics([
        (0.0, "REST", {"width_ratio": rest[0], "height_ratio": rest[1]}, 1.0),
        (0.1, "AA", {"width_ratio": aa[0], "height_ratio": aa[1]}, 1.0),
        (0.2, "AA", {"width_ratio": aa[0], "height_ratio": aa[1]}, 1.0),
        (0.3, "REST", {"width_ratio": aa[0], "height_ratio": aa[1]}, 1.0),
        (0.4, "REST", {"width_ratio": rest[0], "height_ratio": rest[1]}, 1.0),
    ], min_transitions=2)
    assert result["status"] == "VISEME_RESPONSE_TIMING_OBSERVED"
    assert result["evaluated_transition_count"] == 2
    assert result["transitions"][0]["response_delay_seconds"] == 0.0
    assert result["transitions"][1]["response_delay_seconds"] == 0.1


def test_viseme_response_timing_reports_unobserved_and_exclusions():
    from viseme_shape_qa import viseme_response_timing_diagnostics, _expected_profile
    rest = _expected_profile("REST")
    result = viseme_response_timing_diagnostics([
        (0.0, "REST", {"width_ratio": rest[0], "height_ratio": rest[1]}, 1.0),
        (0.1, "AA", {"width_ratio": rest[0], "height_ratio": rest[1]}, 1.0),
        (0.2, "REST", None, 0.2),
        (0.8, "O", None, 1.0),
    ], min_transitions=1)
    assert result["delayed_transition_count"] == 1
    assert result["excluded_low_visibility_count"] == 1
    assert result["excluded_timestamp_gap_count"] == 1
    assert result["status"] == "VISEME_RESPONSE_TIMING_REVIEW"


def test_viseme_response_timing_handles_missing_timeline_and_invalid_inputs():
    import pytest
    from viseme_shape_qa import viseme_response_timing_diagnostics
    assert viseme_response_timing_diagnostics([], has_phoneme_timeline=False)["status"] == "NO_PHONEME_TIMELINE"
    with pytest.raises(ValueError, match="strictly increasing"):
        viseme_response_timing_diagnostics([
            (0.1, "REST", {"width_ratio": .1, "height_ratio": .1}, 1),
            (0.1, "AA", {"width_ratio": .2, "height_ratio": .2}, 1)])
    with pytest.raises(ValueError, match="finite and positive"):
        viseme_response_timing_diagnostics([
            (0, "REST", {"width_ratio": 0, "height_ratio": .1}, 1),
            (.1, "AA", {"width_ratio": .2, "height_ratio": .2}, 1)])


def test_analyzer_includes_viseme_response_timing_diagnostics(tmp_path):
    video = _fixture_video(tmp_path)
    story = _story()
    story["scenes"][0]["objects"][0]["phonemes"] = [
        {"start": i * .25, "end": (i + 1) * .25,
         "phoneme": "a" if i % 2 == 0 else "m"} for i in range(8)]
    report = analyze_rendered_lipsync(video, story, min_samples=3)
    assert "viseme_response_timing" in report["characters"][0]
    assert report["characters"][0]["viseme_response_timing"]["candidate_transition_count"] > 0


def test_viseme_hold_stability_observes_stable_authored_runs():
    from viseme_shape_qa import viseme_hold_stability_diagnostics, _expected_profile
    rest = _expected_profile("REST")
    aa = _expected_profile("AA")
    samples = (
        [(i * .05, "REST", {"width_ratio": rest[0], "height_ratio": rest[1]}, 1.0)
         for i in range(3)]
        + [(0.2 + i * .05, "AA", {"width_ratio": aa[0], "height_ratio": aa[1]}, 1.0)
           for i in range(3)]
    )
    result = viseme_hold_stability_diagnostics(samples)
    assert result["status"] == "VISEME_HOLD_STABILITY_OBSERVED"
    assert result["candidate_run_count"] == 2
    assert result["evaluated_run_count"] == 2
    assert all(run["status"] == "VISEME_HOLD_STABLE" for run in result["runs"])


def test_viseme_hold_stability_flags_shape_drift_inside_a_run():
    from viseme_shape_qa import viseme_hold_stability_diagnostics, _expected_profile
    width, height = _expected_profile("AA")
    samples = [
        (i * .05, "AA", {"width_ratio": width * scale, "height_ratio": height}, 1.0)
        for i, scale in enumerate((1.0, 1.0, 0.08, 0.06))
    ]
    result = viseme_hold_stability_diagnostics(
        samples, min_runs=1, max_mean_log_error=0.4, max_error_drift=0.2)
    assert result["status"] == "VISEME_HOLD_STABILITY_REVIEW"
    assert result["runs"][0]["status"] == "VISEME_HOLD_DRIFT_REVIEW"
    assert result["max_error_drift"] > 0.2


def test_viseme_hold_stability_handles_exclusions_and_missing_timeline():
    from viseme_shape_qa import viseme_hold_stability_diagnostics, _expected_profile
    width, height = _expected_profile("REST")
    samples = [
        (0.0, "REST", {"width_ratio": width, "height_ratio": height}, 1.0),
        (0.05, "REST", None, 1.0),
        (0.10, "REST", {"width_ratio": width, "height_ratio": height}, 0.1),
        (0.15, "AA", None, 1.0),
    ]
    missing = viseme_hold_stability_diagnostics([], has_phoneme_timeline=False)
    result = viseme_hold_stability_diagnostics(samples, min_runs=1, min_run_samples=2)
    assert missing["status"] == "NO_PHONEME_TIMELINE"
    assert result["missing_shape_count"] == 1
    assert result["excluded_low_visibility_count"] == 1
    assert result["status"] == "INSUFFICIENT_VISIBLE_HOLD_RUNS"


def test_viseme_hold_stability_rejects_invalid_samples_and_thresholds():
    import pytest
    from viseme_shape_qa import viseme_hold_stability_diagnostics
    with pytest.raises(ValueError, match="strictly increasing"):
        viseme_hold_stability_diagnostics([
            (0.1, "REST", None, 1.0), (0.1, "REST", None, 1.0)])
    with pytest.raises(ValueError, match="finite and positive"):
        viseme_hold_stability_diagnostics([
            (0.0, "REST", {"width_ratio": 0, "height_ratio": .1}, 1.0)])
    with pytest.raises(ValueError, match="thresholds"):
        viseme_hold_stability_diagnostics([], max_error_drift=-0.1)


def test_analyzer_includes_viseme_hold_stability_diagnostics(tmp_path):
    video = _fixture_video(tmp_path)
    story = _story()
    story["scenes"][0]["objects"][0]["phonemes"] = [
        {"start": i * .25, "end": (i + 1) * .25,
         "phoneme": "a" if i % 2 == 0 else "m"} for i in range(8)]
    report = analyze_rendered_lipsync(video, story, min_samples=3)
    assert "viseme_hold_stability" in report["characters"][0]
    assert "candidate_run_count" in report["characters"][0]["viseme_hold_stability"]
