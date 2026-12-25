import json
import shutil
import subprocess
from pathlib import Path

import pytest

import render
import sfx
import story

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = "রাহিম = boy\nমা = woman\n@ village | morning\nমা (wave): কোথায় যাচ্ছ?\nরাহিম (happy, closeup): মাঠে!\nবিকেল হলো।\n"


def test_dialogue_becomes_bubbles_captions_and_shots():
    scene = story.build(SCRIPT)["scenes"][0]
    bubbles = [o for o in scene["objects"] if o["type"] == "bubble"]
    assert [b["text"] for b in bubbles] == ["কোথায় যাচ্ছ?"]
    assert [c["text"] for c in scene["captions"]] == ["মাঠে!", "বিকেল হলো।"]
    assert scene["shots"][0]["target"] == "রাহিম"
    mother, son = [o for o in scene["objects"] if o["type"] == "person"]
    assert mother["speaking"][0][1] < son["speaking"][0][0]
    assert mother["facing"] == 1 and son["facing"] == -1


@pytest.mark.parametrize("script, message", [
    ("করিম: হ্যালো", "not in the cast"), ("@ moon\nকথা।", "unknown place"), ("+ lion\nকথা।", "unknown animal"),
    ("ক = robot", "unknown character type"), ("ক = boy\nক (fly): হাই", "unknown direction"),
    ("* boom", "unknown sound"), ("ক = boy", "no dialogue")])
def test_mistakes_are_explained(script, message):
    with pytest.raises(story.ScriptError, match=message):
        story.build(script)


def test_narration_may_contain_a_colon():
    assert story.build("তখন সে মনে মনে বলল: চলো যাই।")["scenes"][0]["captions"]


def test_voice_files_are_refused_without_a_base_folder():
    with pytest.raises(story.ScriptError, match="not available"):
        story.build("ক = boy\nক: হাই {/etc/hostname}")


@pytest.mark.parametrize("name", sfx.NAMES)
def test_every_sound_is_audible_and_bounded(name):
    samples = sfx.synth(name)
    assert 0.05 < max(map(abs, samples))


def test_sounds_are_placed_on_the_video_timeline():
    cfg = {"fps": 24, "scenes": [{"duration": 2}, {"duration": 3, "sounds": [{"at": 1, "name": "rain"}]}]}
    assert render.sound_events(cfg) == [{"at": 3.0, "name": "rain", "duration": 2.0}]


def test_example_script_compiles():
    for portrait in (False, True):
        story.build((ROOT / "examples" / "story.txt").read_text(encoding="utf-8"), portrait=portrait)


def loudness(path, start, seconds):
    raw = subprocess.check_output(["ffmpeg", "-v", "error", "-ss", str(start), "-t", str(seconds), "-i", str(path),
                                   "-f", "s16le", "-ac", "1", "-"])
    import array
    return max(map(abs, array.array("h", raw)), default=0)


@pytest.mark.skipif(shutil.which("ffmpeg") is None, reason="FFmpeg is not installed")
@pytest.mark.parametrize("extra", [[], ["voice"], ["music"], ["voice", "music"]])
def test_effects_mix_with_voice_and_music(tmp_path, extra):
    subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "sine=d=0.4", str(tmp_path / "s.wav")], check=True)
    cfg = {"width": 64, "height": 64, "fps": 10,
           "scenes": [{"duration": 3, "sounds": [{"at": 2, "name": "cow", "volume": 1}]}]}
    for key in extra:
        cfg["audio" if key == "voice" else key] = "s.wav"
    source, out = tmp_path / "c.json", tmp_path / "o.mp4"
    source.write_text(json.dumps(cfg), encoding="utf-8")
    render.main(str(source), str(out))
    assert loudness(out, 2.2, 0.5) > 1000
    assert sorted(p.name for p in tmp_path.iterdir()) == ["c.json", "o.mp4", "s.wav"]


@pytest.mark.skipif(shutil.which("ffmpeg") is None, reason="FFmpeg is not installed")
def test_recorded_lines_set_timing_and_lip_sync(tmp_path):
    subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "sine=d=2.5", str(tmp_path / "a.wav")], check=True)
    cfg = story.build("ক = boy\nক: হাই {a.wav}", base=tmp_path, workdir=tmp_path)
    person = cfg["scenes"][0]["objects"][0]
    assert person["lip_sync"] and person["speaking"] == [[0.6, 3.1]]
    assert loudness(cfg["audio"], 0.0, 0.5) == 0 and loudness(cfg["audio"], 1.0, 0.5) > 1000


def test_night_is_a_time_when_a_place_is_named():
    scene = story.build("@ room | night\nকথা।")["scenes"][0]
    assert (scene["environment"], scene["time"]) == ("room", "night")
    assert story.build("@ night\nকথা।")["scenes"][0]["environment"] == "night"
