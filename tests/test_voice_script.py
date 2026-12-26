import shutil
import subprocess
from pathlib import Path

import pytest

import story
import tts

pytestmark = pytest.mark.skipif(not shutil.which("ffmpeg"), reason="FFmpeg is required")
SCRIPT = "রাহিম = boy\nমা = woman\n@ village\nসকাল হলো।\nমা: রাহিম!\nরাহিম: আসছি মা!\n"


def fake(calls):
    def speak(text, preset, path):
        calls.append((text, preset))
        subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i", "sine=duration=2", str(path)],
                       check=True)
    return speak


def test_every_line_is_voiced_by_its_character_and_characters_lip_sync(tmp_path):
    calls = []
    cfg = story.build(SCRIPT, workdir=tmp_path, speak=fake(calls))
    assert calls == [("সকাল হলো।", None), ("রাহিম!", "woman"), ("আসছি মা!", "boy")]
    assert Path(cfg["audio"]).is_file()
    people = [o for o in cfg["scenes"][0]["objects"] if o["type"] == "person"]
    assert all(p["lip_sync"] for p in people)
    spoken = [c["end"] - c["start"] for c in cfg["scenes"][0]["captions"]]
    assert spoken == pytest.approx([2.0, 2.0, 2.0], abs=0.1)


def test_every_character_type_has_a_voice():
    assert set(tts.VOICES) == {None, *story.PRESETS}
