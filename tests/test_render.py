import importlib.util
import json
import shutil
import subprocess
from pathlib import Path

import pytest

spec = importlib.util.spec_from_file_location("render", Path(__file__).parents[1] / "render.py")
render = importlib.util.module_from_spec(spec)
spec.loader.exec_module(render)


def test_easing_bounds():
    assert render.ease(-1) == 0
    assert render.ease(2) == 1


def test_linear_easing():
    assert render.ease(0.25, "linear") == 0.25


def test_ease_in_out_alias():
    assert render.ease(0, "ease_in_out") == 0
    assert render.ease(0.5, "ease_in_out") == pytest.approx(0.5)
    assert render.ease(1, "ease_in_out") == 1


def test_unknown_easing_rejected():
    with pytest.raises(ValueError, match="Unsupported easing"):
        render.ease(0.5, "unknown")


def test_scene_validation():
    cfg = {"width": 640, "height": 360, "fps": 24,
           "scenes": [{"duration": 2, "objects": [{"type": "circle", "x": 10, "y": 10, "r": 5}]}]}
    assert render.validate(cfg) == (640, 360, 24)


def test_invalid_scene_rejected():
    with pytest.raises(ValueError):
        render.validate({"scenes": []})


def test_person_opacity_applied():
    from PIL import Image
    layer = Image.new("RGBA", (100, 120), (0, 0, 0, 0))
    render.draw_object(layer, {"type": "person", "x": 50, "y": 110, "size": 90, "opacity": 0.5}, 0, 1, None)
    alphas = [a for a in layer.getchannel("A").getdata() if a]
    assert alphas
    assert max(alphas) in range(126, 129)


def test_advanced_demo_has_no_missing_audio_dependency():
    demo = json.loads((Path(__file__).parents[1] / "examples" / "advanced_demo.json").read_text(encoding="utf-8"))
    assert "audio" not in demo


@pytest.mark.skipif(shutil.which("ffmpeg") is None, reason="FFmpeg is not installed")
def test_mp4_render_integration(tmp_path):
    scene = {"width": 64, "height": 64, "fps": 2,
             "scenes": [{"duration": 1, "background": "#FFFFFF",
                         "objects": [{"type": "circle", "x": 32, "y": 32, "r": 10, "color": "#FF0000"}]}]}
    source, output = tmp_path / "scene.json", tmp_path / "render.mp4"
    source.write_text(json.dumps(scene), encoding="utf-8")
    render.main(str(source), str(output))
    assert output.is_file() and output.stat().st_size > 0
    probe = subprocess.run(["ffmpeg", "-v", "error", "-i", str(output), "-f", "null", "-"], capture_output=True, text=True)
    assert probe.returncode == 0, probe.stderr


def test_missing_audio_fails_before_render(tmp_path):
    scene = {"width": 64, "height": 64, "fps": 2, "audio": str(tmp_path / "absent.mp3"),
             "scenes": [{"duration": 1, "objects": []}]}
    source, output = tmp_path / "scene.json", tmp_path / "render.mp4"
    source.write_text(json.dumps(scene), encoding="utf-8")
    with pytest.raises(FileNotFoundError, match="Audio file not found"):
        render.main(str(source), str(output))
    assert not output.exists()


def test_person_articulated_wave_and_expression_render():
    from PIL import Image
    layer = Image.new("RGBA", (240, 260), (0, 0, 0, 0))
    render.draw_object(layer, {"type": "person", "x": 120, "y": 245, "size": 180,
                               "arm_pose": "wave", "walk": True, "speaking": [[0, 1]],
                               "expression": "surprised"}, 0.2, 1, None)
    assert layer.getchannel("A").getbbox() is not None


def test_person_supports_hands_on_hips_and_blink_timing():
    from PIL import Image
    layer = Image.new("RGBA", (240, 260), (0, 0, 0, 0))
    render.draw_object(layer, {"type": "person", "x": 120, "y": 245, "size": 180,
                               "arm_pose": "hands_on_hips", "expression": "sad",
                               "blink_period": 2.0}, 0.12, 1, None)
    assert layer.getchannel("A").getbbox() is not None



def test_camera_pan_and_zoom_preserve_frame_size():
    from PIL import Image
    frame = Image.new("RGBA", (100, 80), (255, 0, 0, 255))
    moved = render.apply_camera(frame, {"from": {"x": 0, "y": 0, "zoom": 1},
                                        "to": {"x": 10, "y": -5, "zoom": 1.5}}, 1, 1)
    assert moved.size == (100, 80)


def test_fade_transition_is_black_at_scene_edges():
    from PIL import Image
    frame = Image.new("RGBA", (20, 20), (255, 255, 255, 255))
    faded = render.apply_transition(frame, {"type": "fade", "duration": 0.5}, 0, 2)
    assert faded.getpixel((10, 10))[:3] == (0, 0, 0)
    visible = render.apply_transition(frame, {"type": "fade", "duration": 0.5}, 1, 2)
    assert visible.getpixel((10, 10))[:3] == (255, 255, 255)


def test_unknown_transition_rejected():
    from PIL import Image
    frame = Image.new("RGBA", (10, 10), (255, 255, 255, 255))
    with pytest.raises(ValueError, match="Unsupported transition"):
        render.apply_transition(frame, "wipe", 0, 1)


def test_invalid_camera_zoom_rejected():
    cfg = {"scenes": [{"duration": 1, "camera": {"from": {"zoom": 5}}, "objects": []}]}
    with pytest.raises(ValueError, match="camera zoom"):
        render.validate(cfg)


def test_audio_envelope_is_language_independent_and_smoothed(monkeypatch):
    import array
    from types import SimpleNamespace
    samples = array.array("h", [0] * 800 + [5000] * 800)
    monkeypatch.setattr(render.subprocess, "run",
                        lambda *args, **kwargs: SimpleNamespace(stdout=samples.tobytes()))
    levels = render.load_audio_envelope("voice.wav", fps=10, sample_rate=8000)
    assert len(levels) == 2
    assert levels[0] == 0
    assert 0 < levels[1] <= 1


def test_lip_sync_requires_audio_before_render(tmp_path):
    scene = {"width": 64, "height": 64, "fps": 2,
             "scenes": [{"duration": 1, "objects": [
                 {"type": "person", "x": 32, "y": 60, "lip_sync": True}]}]}
    source, output = tmp_path / "scene.json", tmp_path / "render.mp4"
    source.write_text(json.dumps(scene), encoding="utf-8")
    with pytest.raises(ValueError, match="top-level 'audio'"):
        render.main(str(source), str(output))
    assert not output.exists()


def test_person_audio_level_changes_mouth_pixels():
    from PIL import Image
    obj = {"type": "person", "x": 120, "y": 245, "size": 180, "lip_sync": True}
    closed = Image.new("RGBA", (240, 260), (0, 0, 0, 0))
    opened = Image.new("RGBA", (240, 260), (0, 0, 0, 0))
    render.draw_person(closed, {**obj, "_audio_level": 0.0}, 0.2)
    render.draw_person(opened, {**obj, "_audio_level": 1.0}, 0.2)
    assert closed.tobytes() != opened.tobytes()


def test_bengali_phonemes_map_to_viseme_classes():
    from lip_sync import phoneme_to_viseme
    assert phoneme_to_viseme("m") == "MBP"
    assert phoneme_to_viseme("a") == "AA"
    assert phoneme_to_viseme("u") == "U"
    assert phoneme_to_viseme("sh") == "REST"  # unknown labels fail safely


def test_phoneme_timeline_selects_correct_viseme_and_time():
    from lip_sync import viseme_at
    timeline = [
        {"start": 0.0, "end": 0.1, "phoneme": "m"},
        {"start": 0.1, "end": 0.3, "phoneme": "a"},
        {"start": 0.3, "end": 0.4, "phoneme": "u"},
    ]
    assert viseme_at(0.05, timeline)["viseme"] == "MBP"
    assert viseme_at(0.20, timeline)["viseme"] == "AA"
    assert viseme_at(0.35, timeline)["viseme"] == "U"
    assert viseme_at(0.50, timeline)["viseme"] == "REST"


def test_phoneme_timeline_rejects_negative_duration():
    from lip_sync import viseme_at
    with pytest.raises(ValueError, match="end must be"):
        viseme_at(0.2, [{"start": 0.3, "end": 0.1, "phoneme": "a"}])


def test_person_phoneme_viseme_changes_mouth_pixels():
    from PIL import Image
    obj = {"type": "person", "x": 120, "y": 245, "size": 180}
    closed = Image.new("RGBA", (240, 260), (0, 0, 0, 0))
    open_mouth = Image.new("RGBA", (240, 260), (0, 0, 0, 0))
    render.draw_person(closed, {**obj, "_viseme_state": {"viseme": "MBP", "opening": 0.02}}, 0.2)
    render.draw_person(open_mouth, {**obj, "_viseme_state": {"viseme": "AA", "opening": 1.0}}, 0.2)
    assert closed.tobytes() != open_mouth.tobytes()


def test_bengali_text_shaping_diagnostics_are_explicit():
    diagnostics = render.text_rendering_diagnostics()
    assert diagnostics["raqm_available"] == render.bengali_text_shaping_available()
    assert diagnostics["engine"] in {"libraqm/HarfBuzz", "Pillow BASIC"}
    if diagnostics["raqm_available"]:
        assert diagnostics["warning"] is None
    else:
        assert "libraqm/HarfBuzz" in diagnostics["warning"]


def test_load_font_returns_a_pillow_font():
    from PIL import ImageFont
    font = render.load_font(None, 24)
    assert callable(getattr(font, "getbbox", None))


def test_two_character_shots_validate_named_targets():
    cfg = {"scenes": [{"duration": 2, "objects": [
        {"type": "person", "name": "a"}, {"type": "person", "name": "b"}],
        "shots": [{"at": 0, "shot": "two_shot", "target": "a", "target2": "b"}]}]}
    assert render.validate(cfg)[0] == 1280
    cfg["scenes"][0]["shots"][0]["target2"] = "missing"
    with pytest.raises(ValueError, match="second shot target"):
        render.validate(cfg)


def test_two_shot_view_includes_both_characters():
    scene = {"duration": 2, "objects": [
        {"type": "person", "name": "a", "x": 250, "y": 600, "size": 300},
        {"type": "person", "name": "b", "x": 950, "y": 600, "size": 300}],
        "shots": [{"at": 0, "shot": "two_shot", "target": "a", "target2": "b"}]}
    view = render.shot_view(scene, (1280, 720), 0)
    assert view is not None
    assert view[2] < 1.5



def test_environment_background_is_deterministic_for_same_place_and_time():
    from PIL import Image
    from environments import draw_environment
    first = Image.new("RGBA", (320, 180), (0, 0, 0, 255))
    second = Image.new("RGBA", (320, 180), (0, 0, 0, 255))
    draw_environment(first, "village", 1.25)
    draw_environment(second, "village", 1.25)
    assert first.tobytes() == second.tobytes()



def test_cubic_easing_has_symmetric_endpoints_and_midpoint():
    assert render.ease(0, "ease_in_out_cubic") == 0
    assert render.ease(0.5, "ease_in_out_cubic") == pytest.approx(0.5)
    assert render.ease(1, "ease_in_out_cubic") == 1


def test_pan_offset_respects_selected_easing():
    scene = {"duration": 2, "pan": {"from": 0, "to": 100, "start": 0,
                                     "end": 2, "easing": "ease_in_out_cubic"}}
    assert render.pan_offset(scene, 0) == 0
    assert render.pan_offset(scene, 1) == pytest.approx(50)
    assert render.pan_offset(scene, 2) == 100
