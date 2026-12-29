import json
import shutil
import subprocess
from pathlib import Path

import pytest
from PIL import Image

import anatomy
import characters
import environments
import render

ROOT = Path(__file__).resolve().parents[1]


def test_bundled_font_renders_bangla_glyphs():
    assert render.BUNDLED_FONT.is_file()
    font = render.load_font(None, 40)
    assert bytes(font.getmask("ক")) != bytes(font.getmask("\U0010FFFF"))


@pytest.mark.parametrize("preset", characters.PRESETS)
def test_hair_never_covers_the_eyes(preset):
    """Eye whites must survive under every hairstyle."""
    layer = Image.new("RGBA", (500, 560), (0, 0, 0, 0))
    render.draw_person(layer, {"type": "person", "preset": preset, "x": 250, "y": 540, "size": 440}, 1.5)
    head = characters.PRESETS[preset]["head"]
    cy = 540 + 440 * anatomy.head_center(preset, head)
    for side in (-1, 1):
        ex = 250 + side * head * 0.4 * 440
        region = layer.crop((int(ex - 20), int(cy - 25), int(ex + 20), int(cy + 10))).convert("RGB")
        assert sum(min(p) > 240 for p in region.getdata()) > 40


@pytest.mark.parametrize("name", environments.NAMES)
def test_environments_are_deterministic_and_opaque(name):
    a, b = Image.new("RGBA", (320, 180)), Image.new("RGBA", (320, 180))
    environments.draw_environment(a, name, 1.0)
    environments.draw_environment(b, name, 1.0)
    assert a.tobytes() == b.tobytes()
    assert a.getchannel("A").getextrema() == (255, 255)


def test_actions_blend_between_poses():
    obj = {"actions": [{"at": 1, "arm_pose": "wave", "blend": 0.4}]}
    assert characters.state_at(obj, 0.5)[1] == "swing"
    assert 0 < characters.state_at(obj, 1.2)[2] < 1
    assert characters.state_at(obj, 2)[1:3] == ("wave", 1.0)


@pytest.mark.parametrize("bad", [{"type": "person", "preset": "robot"},
                                 {"type": "person", "arm_pose": "fly"},
                                 {"type": "prop", "name": "ufo"}])
def test_typos_are_rejected(bad):
    with pytest.raises(ValueError):
        render.validate({"scenes": [{"duration": 1, "objects": [bad]}]})


@pytest.mark.parametrize("mode", sorted(render.TWO_SCENE_TRANSITIONS))
def test_two_scene_transitions_start_old_and_end_new(mode):
    old, new = Image.new("RGBA", (64, 36), "red"), Image.new("RGBA", (64, 36), "blue")
    assert render.compose(old, new, mode, 0).getpixel((40, 18))[:3] == (255, 0, 0)
    assert render.compose(old, new, mode, 1).getpixel((40, 18))[:3] == (0, 0, 255)


@pytest.mark.skipif(shutil.which("ffmpeg") is None, reason="FFmpeg is not installed")
def test_short_narration_does_not_truncate_video(tmp_path):
    voice, music = tmp_path / "v.wav", tmp_path / "m.wav"
    for path, seconds in ((voice, 0.5), (music, 0.4)):
        subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", f"sine=d={seconds}", str(path)], check=True)
    for extra in ({"audio": "v.wav"}, {"audio": "v.wav", "music": "m.wav"}, {"music": "m.wav"}):
        cfg = {"width": 64, "height": 64, "fps": 10, "scenes": [{"duration": 2, "environment": "park"}], **extra}
        source, out = tmp_path / "s.json", tmp_path / "o.mp4"
        source.write_text(json.dumps(cfg), encoding="utf-8")
        render.main(str(source), str(out))
        seconds = float(subprocess.check_output(["ffprobe", "-v", "error", "-show_entries", "format=duration",
                                                 "-of", "csv=p=0", str(out)]))
        assert seconds == pytest.approx(2, abs=0.15)


def test_all_examples_validate():
    for path in sorted((ROOT / "examples").glob("*.json")):
        render.load_config(path)

@pytest.mark.parametrize("phonemes", [
    [{"start": 0.2, "end": 0.1, "phoneme": "a"}],
    [{"start": float("nan"), "end": 0.2, "phoneme": "a"}],
    [{"start": 0.0, "end": 0.3, "phoneme": "a"},
     {"start": 0.2, "end": 0.4, "phoneme": "b"}],
    [{"start": 0.0, "end": 1.1, "phoneme": "a"}],
    [{"start": 0.0, "end": 0.2, "phoneme": ""}],
])
def test_invalid_phoneme_timelines_are_rejected(phonemes):
    cfg = {"scenes": [{"duration": 1, "objects": [
        {"type": "person", "x": 100, "y": 100, "phonemes": phonemes}
    ]}]}
    with pytest.raises(ValueError):
        render.validate(cfg)


def test_valid_phoneme_timeline_is_accepted():
    cfg = {"scenes": [{"duration": 1, "objects": [
        {"type": "person", "x": 100, "y": 100, "phonemes": [
            {"start": 0.0, "end": 0.2, "phoneme": "b"},
            {"start": 0.2, "end": 0.6, "phoneme": "a"},
        ]}
    ]}]}
    assert render.validate(cfg) == (1280, 720, 24)
