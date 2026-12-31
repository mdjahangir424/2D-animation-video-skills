import copy
import json
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).parents[1]
sys.path.insert(0, str(ROOT))

import editor  # noqa: E402
import render  # noqa: E402
import sfx  # noqa: E402
import story  # noqa: E402

SCRIPT = "রাহিম = boy\n@ village | day\nরাহিম: মা, আমি আসছি!\nবিকেল হয়ে গেল।\n"


def build():
    return story.build(SCRIPT)


def test_no_edit_keeps_the_config():
    config = build()
    assert editor.apply_edits(config, [{}]) == config


def test_edits_change_a_copy():
    config = build()
    original = copy.deepcopy(config)
    edited = editor.apply_edits(config, [{"environment": "beach", "time": "night", "weather": "storm"}])
    scene = edited["scenes"][0]
    assert (scene["environment"], scene["time"], scene["weather"]) == ("beach", "night", "storm")
    assert {"rain", "thunder"} <= {s["name"] for s in scene["sounds"]}
    assert config == original
    render.validate(edited)


def test_clearing_weather_removes_its_sounds():
    config = story.build(SCRIPT.replace("day", "rain") + "* rain\n")
    scene = editor.apply_edits(config, [{"weather": "none"}])["scenes"][0]
    assert "weather" not in scene
    assert [s for s in scene["sounds"] if s["name"] == "rain"] == [s for s in scene["sounds"] if "volume" not in s]


def test_close_shot_moves_bubbles_to_captions():
    edited = editor.apply_edits(build(), [{"shot": "closeup"}])["scenes"][0]
    assert not [o for o in edited["objects"] if o["type"] == "bubble"]
    assert "মা, আমি আসছি!" in [c["text"] for c in edited["captions"]]


def test_text_edit_and_removal():
    config = build()
    (first, i, _), (second, j, _) = editor.text_items(config["scenes"][0])
    edited = editor.apply_edits(config, [{"texts": {(first, i): "নতুন লাইন", (second, j): "  "}}])
    assert [t for *_, t in editor.text_items(edited["scenes"][0])] == ["নতুন লাইন"]


def test_thumbnail_size():
    assert editor.thumbnail(build(), 0).size == (480, 270)


def test_worker_count(monkeypatch):
    monkeypatch.delenv("RENDER_WORKERS", raising=False)
    assert render.worker_count(10) == 1
    monkeypatch.setenv("RENDER_WORKERS", "3")
    assert render.worker_count(10) == 3
    monkeypatch.setenv("RENDER_WORKERS", "zero")
    with pytest.raises(ValueError):
        render.worker_count(10)


@pytest.mark.skipif(not shutil.which("ffmpeg"), reason="ffmpeg not installed")
def test_parallel_render_matches_serial(tmp_path, monkeypatch):
    config = story.build("রাহিম = boy\n@ park\nরাহিম: হাই!\n@ river | rain\nবৃষ্টি।\n")
    config.update(width=320, height=180)
    for scene in config["scenes"]:
        # Keep Story Builder action timestamps inside their generated scene duration.
        # This test compares serial and parallel output, not duration truncation.
        scene["sounds"] = []
    source = tmp_path / "scene.json"
    source.write_text(json.dumps(config), encoding="utf-8")
    hashes = []
    for workers in ("1", "2"):
        monkeypatch.setenv("RENDER_WORKERS", workers)
        output = tmp_path / f"{workers}.mp4"
        subprocess.run([sys.executable, str(ROOT / "render.py"), str(source), str(output)],
                       check=True, timeout=120)
        hashes.append(subprocess.run(["ffmpeg", "-v", "error", "-i", str(output), "-f", "framemd5", "-"],
                                     check=True, capture_output=True, text=True).stdout)
    assert hashes[0] == hashes[1]


@pytest.mark.skipif(not shutil.which("ffmpeg"), reason="ffmpeg not installed")
def test_app_previews_edits_and_renders():
    testing = pytest.importorskip("streamlit.testing.v1")
    app = testing.AppTest.from_file(str(ROOT / "app.py"), default_timeout=120).run()
    app.radio[0].set_value("সংলাপ স্ক্রিপ্ট").run()
    app.text_area[0].set_value(SCRIPT)
    app.button[0].click().run()
    assert not app.exception and not app.error
    next(s for s in app.selectbox if s.label == "ব্যাকগ্রাউন্ড").set_value("beach").run()
    app.button(key="render_button").click().run()
    assert not app.exception and not app.error
    assert app.session_state["video"][1].endswith("video.mp4")
    assert '"beach"' in app.session_state["video"][2]


VOICE_APP = """
import io, sys, wave
sys.path.insert(0, {root!r})
import streamlit as st
import app

class Voice:
    name = "voice.wav"
    def getvalue(self):
        buffer = io.BytesIO()
        with wave.open(buffer, "wb") as w:
            w.setnchannels(1); w.setsampwidth(2); w.setframerate(8000)
            w.writeframes(bytes(16000))
        return buffer.getvalue()

def no_model(*args, **kwargs):
    raise RuntimeError("no speech model in tests")

original = st.file_uploader
st.file_uploader = lambda label, **kw: Voice() if "narration" in label else None
app.transcribe_words = no_model
try:
    app.run_app()
finally:
    st.file_uploader = original
"""


@pytest.mark.skipif(not shutil.which("ffprobe"), reason="ffmpeg not installed")
def test_app_voice_mode_builds_a_preview():
    testing = pytest.importorskip("streamlit.testing.v1")
    app = testing.AppTest.from_string(VOICE_APP.format(root=str(ROOT)), default_timeout=120).run()
    app.text_area[0].set_value("রাহিম পার্কে গেল। সে খুশি।")
    app.button[0].click().run()
    assert not app.exception and not app.error
    assert len(app.session_state["project"]["config"]["scenes"]) == 2


def test_script_video_has_natural_sound_and_opt_in_music():
    cfg = story.build("@ village\nএক।\n@ river | night\n~ sad\nদুই।\n@ room\n~ none\nতিন।\n")
    first, second, third = cfg["scenes"]
    assert (first["mood"], second["mood"], third["mood"]) == ("calm", "sad", "none")
    assert [s["name"] for s in first["sounds"]] == ["birds", "leaves"]
    assert {s["name"] for s in second["sounds"]} == {"crickets", "water", "leaves", "frogs", "splash"}
    assert not third["sounds"]
    assert not [e for e in render.sound_events(cfg) if e["name"] == "music"]  # off by default
    cfg["builtin_music"] = True
    events = render.sound_events(cfg)
    assert [e["mood"] for e in events if e["name"] == "music"] == ["calm", "sad"]
    cfg["music"] = "own.mp3"
    assert not [e for e in render.sound_events(cfg) if e["name"] == "music"]


def test_editor_changes_sound_and_music_with_the_place():
    cfg = story.build("@ village\n* cow\nএক।\n")
    scene = editor.apply_edits(cfg, [{"environment": "beach", "mood": "happy"}])["scenes"][0]
    assert scene["mood"] == "happy"
    assert {s["name"] for s in scene["sounds"]} == {"cow", "water", "wind"}


@pytest.mark.parametrize("name", sfx.NAMES)
def test_every_sound_is_audible_and_in_range(name):
    samples = sfx.synth(name)
    assert 0.02 < max(map(abs, samples)) <= 1.5


@pytest.mark.parametrize("mood", sfx.MOODS)
def test_music_has_no_silent_gaps(mood):
    samples = sfx.music(mood, 6)
    assert len(samples) == 6 * sfx.RATE
    for second in range(1, 5):
        assert max(map(abs, samples[second * sfx.RATE:(second + 1) * sfx.RATE])) > 0.02
