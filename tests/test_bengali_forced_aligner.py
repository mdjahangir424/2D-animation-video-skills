import json
import sys
from pathlib import Path

import pytest

from bengali_forced_aligner import align_bengali_audio, parse_textgrid


TEXTGRID = '''File type = "ooTextFile"
Object class = "TextGrid"

xmin = 0
xmax = 1.0
tiers? <exists>
size = 2
item []:
    item [1]:
        class = "IntervalTier"
        name = "words"
        xmin = 0
        xmax = 1.0
        intervals: size = 1
        intervals [1]:
            xmin = 0.0
            xmax = 1.0
            text = "বাংলা"
    item [2]:
        class = "IntervalTier"
        name = "phones"
        xmin = 0
        xmax = 1.0
        intervals: size = 2
        intervals [1]:
            xmin = 0.0
            xmax = 0.4
            text = "b"
        intervals [2]:
            xmin = 0.4
            xmax = 1.0
            text = "a"
'''


def test_parse_textgrid_normalizes_word_and_phone_tiers():
    result = parse_textgrid(TEXTGRID)
    assert result["words"][0]["word"] == "বাংলা"
    assert result["words"][0]["id"] == "w1"
    assert [phone["phoneme"] for phone in result["phonemes"]] == ["b", "a"]
    assert all(phone["word_id"] == "w1" for phone in result["phonemes"])


def test_parse_textgrid_requires_word_and_phone_tiers():
    with pytest.raises(ValueError, match="words.*phones"):
        parse_textgrid('item [1]:\n class = "IntervalTier"\n name = "words"')


def test_parse_textgrid_rejects_invalid_times():
    invalid = TEXTGRID.replace("xmax = 0.4", "xmax = -0.4")
    with pytest.raises(ValueError, match="negative"):
        parse_textgrid(invalid)


def test_adapter_runs_external_script_and_writes_json(tmp_path):
    audio = tmp_path / "voice.wav"
    audio.write_bytes(b"test audio placeholder")
    aligner = tmp_path / "align.py"
    aligner.write_text(
        "import sys\\nfrom pathlib import Path\\n"
        "Path(sys.argv[3]).write_text(" + repr(TEXTGRID) + ", encoding='utf-8')\\n",
        encoding="utf-8",
    )
    output = tmp_path / "aligned.json"
    result = align_bengali_audio(
        audio, "বাংলা বলি", aligner, output,
        python_executable=sys.executable,
    )
    saved = json.loads(output.read_text(encoding="utf-8"))
    assert result["aligner"] == "montreal_forced_aligner_bangla"
    assert len(saved["words"]) == 1
    assert saved["phonemes"][0]["word"] == "বাংলা"
    assert output.with_suffix(".lab").read_text(encoding="utf-8").strip() == "বাংলা বলি"


def test_adapter_rejects_missing_audio(tmp_path):
    aligner = tmp_path / "align.py"
    aligner.write_text("", encoding="utf-8")
    with pytest.raises(FileNotFoundError, match="Audio file"):
        align_bengali_audio(tmp_path / "missing.wav", "কথা", aligner, tmp_path / "out.json")
