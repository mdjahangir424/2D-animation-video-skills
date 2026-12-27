import json
import shutil
import subprocess
from pathlib import Path

import pytest
from PIL import ImageChops

import render
import sfx
import story

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = "রাহিম = boy\nমা = woman\n@ village | morning\nমা (wave): কোথায় যাচ্ছ?\nরাহিম (happy, closeup): মাঠে!\nবিকেল হলো।\n"


def test_dialogue_becomes_captions_and_shots():
    scene = story.build(SCRIPT)["scenes"][0]
    assert not [o for o in scene["objects"] if o["type"] == "bubble"]
    assert [c["text"] for c in scene["captions"]] == ["কোথায় যাচ্ছ?", "মাঠে!", "বিকেল হলো।"]
    assert [(shot["shot"], shot.get("target")) for shot in scene["shots"]] == [
        ("medium", "মা"), ("closeup", "রাহিম"), ("wide", None)
    ]
    mother, son = [o for o in scene["objects"] if o["type"] == "person"]
    assert mother["speaking"][0][1] < son["speaking"][0][0]
    assert mother["facing"] == 1 and son["facing"] == -1


def test_story_driven_shots_follow_narration_dialogue_and_emotion():
    script = (
        "রাহিম = boy\nমা = woman\n@ village | morning\n"
        "বর্ণনা: গ্রামের সকাল হলো।\n"
        "রাহিম: মা, আমি মাঠে যাচ্ছি।\n"
        "রাহিম: গরুগুলো দেখে আসি।\n"
        "মা (sad): সাবধানে যাস বাবা।\n"
        "মা: সন্ধ্যার আগে ফিরিস।\n"
        "বর্ণনা: রাহিম মাঠের পথে হাঁটল।\n"
    )
    shots = story.build(script)["scenes"][0]["shots"]
    assert [(shot["shot"], shot.get("target")) for shot in shots] == [
        ("wide", None),
        ("medium", "রাহিম"),
        ("closeup", "মা"),
        ("medium", "মা"),
        ("wide", None),
    ]
    assert shots[2]["push"] == 0.06
    assert [shot["at"] for shot in shots] == sorted(shot["at"] for shot in shots)


def test_story_shots_avoid_redundant_cuts_for_same_speaker():
    script = "ক = boy\nক: এক।\nক: দুই।\nক: তিন।\n"
    shots = story.build(script)["scenes"][0]["shots"]
    assert len(shots) == 1
    assert shots[0]["shot"] == "medium"
    assert shots[0]["target"] == "ক"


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


def test_two_shot_and_over_shoulder_require_two_characters_and_compile():
    script = ("রাহিম = boy\nমা = woman\n@ village\n"
              "রাহিম (two_shot): চল মা।\nমা (over_shoulder): আগে তুই যা।\n")
    shots = story.build(script)["scenes"][0]["shots"]
    assert [(s["shot"], s["target"], s["target2"]) for s in shots] == [
        ("two_shot", "রাহিম", "মা"), ("over_shoulder", "মা", "রাহিম")
    ]


def test_two_character_shots_reject_single_character_scene():
    with pytest.raises(story.ScriptError, match="requires at least two characters"):
        story.build("রাহিম = boy\nরাহিম (two_shot): চলি।")



def test_recurring_characters_keep_identity_position_and_scale_across_scenes():
    script = (
        "রাহিম = boy\nমা = woman\nদাদু = elder\n"
        "@ village | morning\nরাহিম: মা, চলি।\nমা: সাবধানে যাস।\n"
        "@ river | sunset\nদাদু: মা, কোথায় রাহিম?\nমা: নদীর ঘাটে।\n"
    )
    scenes = story.build(script)["scenes"]
    first = {o["name"]: o for o in scenes[0]["objects"] if o["type"] == "person"}
    second = {o["name"]: o for o in scenes[1]["objects"] if o["type"] == "person"}
    mother_a, mother_b = first["মা"], second["মা"]
    assert mother_a["character_id"] == mother_b["character_id"] == "মা"
    assert mother_a["preset"] == mother_b["preset"] == "woman"
    assert (mother_a["x"], mother_a["y"], mother_a["size"]) == (
        mother_b["x"], mother_b["y"], mother_b["size"]
    )


def test_recurring_character_stage_slot_does_not_depend_on_speaker_order():
    script = (
        "রাহিম = boy\nমা = woman\n@ village\nমা: এসো।\nরাহিম: আসছি।\n"
        "@ field\nরাহিম: চল মা।\nমা: যাচ্ছি।\n"
    )
    scenes = story.build(script)["scenes"]
    positions = []
    for scene in scenes:
        actor = next(o for o in scene["objects"] if o.get("type") == "person" and o["name"] == "মা")
        positions.append((actor["x"], actor["size"], actor["character_id"]))
    assert positions[0] == positions[1]


@pytest.mark.parametrize("portrait", [False, True])
def test_every_spoken_line_is_visible_on_screen(portrait):
    script = (ROOT / "examples" / "story.txt").read_text(encoding="utf-8")
    cfg = story.build(script, portrait=portrait)
    written = [beat["text"] for scene in story.parse(script)[1] for beat in scene["beats"] if "text" in beat]
    assert [c["text"] for scene in cfg["scenes"] for c in scene["captions"]] == written
    size = (cfg["width"], cfg["height"])
    for scene in cfg["scenes"]:
        for caption in scene["captions"]:
            middle = (caption["start"] + caption["end"]) / 2
            shown = render.render_frame(cfg, scene, size, middle).convert("RGB")
            hidden = render.render_frame(cfg, dict(scene, captions=[]), size, middle).convert("RGB")
            box = ImageChops.difference(shown, hidden).getbbox()
            assert box, caption["text"]
            left, top, right, bottom = box
            assert 0 < left < right < size[0] and 0 < top < bottom < size[1], caption["text"]


def test_compiler_exports_stable_speaker_and_emotion_metadata():
    script = (
        "রাহিম = boy\nকরিম = man\n@ village | morning\n"
        "রাহিম (happy): চল করিম!\n"
        "করিম (sad): আজ মন ভালো নেই।\n"
        "বর্ণনা: গ্রামের সকাল।\n"
    )
    scene = story.build(script)["scenes"][0]
    by_text = {caption["text"]: caption for caption in scene["captions"]}
    rahim = by_text["চল করিম!"]
    karim = by_text["আজ মন ভালো নেই।"]
    narration = by_text["গ্রামের সকাল।"]
    assert (rahim["speaker_id"], rahim["speaker"], rahim["emotion"]) == ("রাহিম", "রাহিম", "happy")
    assert (karim["speaker_id"], karim["speaker"], karim["emotion"]) == ("করিম", "করিম", "sad")
    assert (narration["speaker_id"], narration["speaker"], narration["emotion"]) == (None, "narrator", "neutral")
    actors = {obj["name"]: obj for obj in scene["objects"] if obj["type"] == "person"}
    assert actors["রাহিম"]["speaker_id"] == "রাহিম"
    assert actors["করিম"]["speaker_id"] == "করিম"
