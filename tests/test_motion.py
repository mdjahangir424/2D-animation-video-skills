import json
import shutil
import subprocess
from pathlib import Path

import pytest

import _paths  # noqa: F401
import mg_core
import mg_engine
import mg_templates

ROOT = Path(__file__).resolve().parents[1]
FIELDS = {
    "intro": {"title": "শিরোনাম", "subtitle": "উপ"}, "title": {"title": "শিরোনাম"},
    "bullets": {"items": ["এক", "দুই"]}, "stats": {"items": [{"value": 5, "label": "পাঁচ"}]},
    "chart": {"data": [{"label": "ক", "value": 1}]}, "quote": {"quote": "কথা", "author": "কেউ"},
    "steps": {"items": ["এক", "দুই"]},
    "comparison": {"left": {"title": "ক", "items": ["১"]}, "right": {"title": "খ"}},
    "lower_third": {"name": "নাম", "role": "পদ"}, "logo_reveal": {}, "outro": {"title": "শেষ", "button": "দেখুন"},
}


def project(*scenes, **extra):
    return mg_engine.load_project(dict({"scale": 0.25, "fps": 24, "scenes": list(scenes)}, **extra))


@pytest.mark.parametrize("name", sorted(FIELDS))
@pytest.mark.parametrize("shape", ["16:9", "9:16"])
def test_every_template_draws(name, shape):
    cfg = project(dict(FIELDS[name], template=name), format=shape)
    env = mg_engine.environment(cfg)
    frame = mg_engine.render_frame(cfg, env, 48)
    assert frame.size == (env["w"], env["h"])
    assert frame.getbbox()


@pytest.mark.parametrize("kind", mg_engine.TRANSITIONS)
def test_every_transition_draws(kind):
    cfg = project({"template": "title", "title": "এক", "duration": 1},
                  {"template": "title", "title": "দুই", "duration": 1, "transition": kind})
    env = mg_engine.environment(cfg)
    assert mg_engine.render_frame(cfg, env, 30).size == (env["w"], env["h"])


def test_loading_twice_does_not_repeat_template_layers():
    cfg = project({"template": "title", "title": "এক"})
    again = mg_engine.load_project(cfg)
    assert again["scenes"] == cfg["scenes"]


def test_easing_ends_and_keyframes():
    for name in mg_core.EASINGS:
        assert mg_core.ease(0, name) == pytest.approx(0, abs=1e-6)
        assert mg_core.ease(1, name) == pytest.approx(1, abs=1e-6)
    frames = [{"t": 0, "v": "10%"}, {"t": 2, "v": "30%", "ease": "linear"}]
    assert mg_core.keyframed(frames, 1) == "20.0%"


@pytest.mark.parametrize("scene", [
    {"duration": 1, "layers": [{"type": "nope"}]},
    {"duration": 1, "layers": [{"type": "text"}]},
    {"duration": 1, "transition": "nope"},
    {"duration": 0},
    {"template": "bullets"},
])
def test_mistakes_are_reported(scene):
    with pytest.raises(ValueError):
        project(scene)


def test_no_music_and_effects_only_when_asked():
    scenes = ({"template": "title", "title": "এক"}, {"template": "title", "title": "দুই", "transition": "wipe"})
    cfg = project(*scenes)
    assert "music" not in cfg and mg_engine.sound_events(cfg) == []
    assert [e["name"] for e in mg_engine.sound_events(project(*scenes, auto_sfx=True))] == ["whoosh"]


def test_srt_captions_are_read(tmp_path):
    (tmp_path / "c.srt").write_text("1\n00:00:00,500 --> 00:00:01,500\nহ্যালো\n", encoding="utf-8")
    cfg = mg_engine.load_project({"srt": "c.srt", "scenes": [{"duration": 2}]}, tmp_path)
    assert cfg["captions"] == [{"start": 0.5, "end": 1.5, "text": "হ্যালো"}]


def test_example_project_is_valid():
    mg_engine.load_project(ROOT / "examples" / "motion_showcase.json")


def test_every_template_is_covered():
    assert set(FIELDS) | {"image_focus"} == set(mg_templates.TEMPLATES)


@pytest.mark.skipif(not shutil.which("ffmpeg"), reason="needs FFmpeg")
@pytest.mark.parametrize("suffix", ["mp4", "gif", "mov"])
def test_export_with_footage_and_sound(tmp_path, suffix):
    clip = tmp_path / "clip.mp4"
    subprocess.run(["ffmpeg", "-loglevel", "error", "-f", "lavfi", "-i", "testsrc=s=160x90:d=1",
                    "-pix_fmt", "yuv420p", str(clip)], check=True)
    source = tmp_path / "p.json"
    source.write_text(json.dumps({"scale": 0.2, "fps": 24, "auto_sfx": True, "scenes": [
        {"template": "image_focus", "src": "clip.mp4", "duration": 0.5},
        {"duration": 0.5, "transition": "slide"}]}), encoding="utf-8")
    out = mg_engine.export(source, tmp_path / f"out.{suffix}")
    assert out.stat().st_size > 0
    assert sorted(p.name for p in tmp_path.iterdir()) == ["clip.mp4", f"out.{suffix}", "p.json"]
