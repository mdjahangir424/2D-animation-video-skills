"""Optional adapter for the Bengali MFA align.py backend.

The backend/model is installed separately by the user. This module never downloads
model weights and does not bundle third-party code or licensed assets.
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import _paths  # noqa: E402,F401  (adds the project folders)

import argparse
import json
import math
import re
import subprocess
import sys
from pathlib import Path


_TIER_RE = re.compile(r'item\s*\[\d+\]\s*:\s*(.*?)(?=item\s*\[\d+\]\s*:|\Z)', re.S)
_INTERVAL_RE = re.compile(
    r'intervals\s*\[\d+\]\s*:\s*'
    r'xmin\s*=\s*([^\r\n]+)\s*'
    r'xmax\s*=\s*([^\r\n]+)\s*'
    r'text\s*=\s*("(?:[^"]|"")*")',
    re.S,
)


def _quoted_value(block: str, field: str) -> str | None:
    match = re.search(rf'^\s*{field}\s*=\s*("(?:[^"]|"")*")\s*$', block, re.M)
    if not match:
        return None
    return match.group(1)[1:-1].replace('""', '"')


def _finite_time(value: str) -> float:
    result = float(value.strip())
    if not math.isfinite(result) or result < 0:
        raise ValueError("TextGrid contains a non-finite or negative timestamp")
    return result


def parse_textgrid(text: str) -> dict:
    """Parse Praat long-format interval tiers named 'words' and 'phones'."""
    tiers = {}
    for block in _TIER_RE.findall(text):
        tier_class = _quoted_value(block, "class")
        name = _quoted_value(block, "name")
        if tier_class != "IntervalTier" or not name:
            continue
        intervals = []
        for start, end, label in _INTERVAL_RE.findall(block):
            left, right = _finite_time(start), _finite_time(end)
            if right < left:
                raise ValueError(f"TextGrid tier {name!r} has a reversed interval")
            value = label[1:-1].replace('""', '"').strip()
            if value:
                intervals.append({"start": left, "end": right, "label": value})
        tiers[name.casefold()] = intervals

    words = tiers.get("words")
    phones = tiers.get("phones") or tiers.get("phonemes")
    if words is None or phones is None:
        raise ValueError("TextGrid must contain IntervalTier tiers named 'words' and 'phones'")

    normalized_words = []
    for index, item in enumerate(words, 1):
        normalized_words.append({
            "id": f"w{index}", "word": item["label"],
            "label": item["label"], "start": item["start"], "end": item["end"],
        })

    normalized_phones = []
    for index, item in enumerate(phones, 1):
        midpoint = (item["start"] + item["end"]) / 2
        owner = next(
            (word for word in normalized_words
             if word["start"] <= midpoint <= word["end"]),
            None,
        )
        normalized_phones.append({
            "id": f"p{index}", "phoneme": item["label"],
            "label": item["label"], "start": item["start"], "end": item["end"],
            "word": owner["word"] if owner else "",
            "word_id": owner["id"] if owner else None,
        })

    return {"words": normalized_words, "phonemes": normalized_phones}


def align_bengali_audio(
    audio_path: str | Path,
    transcript: str,
    aligner_script: str | Path,
    output_path: str | Path,
    python_executable: str = sys.executable,
    beam: int = 100,
    retry_beam: int = 400,
    timeout_seconds: int = 900,
) -> dict:
    """Run a separately installed Bengali MFA align.py and normalize its TextGrid."""
    audio = Path(audio_path).expanduser().resolve()
    script = Path(aligner_script).expanduser().resolve()
    output = Path(output_path).expanduser().resolve()
    if not audio.is_file():
        raise FileNotFoundError(f"Audio file not found: {audio}")
    if not script.is_file():
        raise FileNotFoundError(f"Bengali align.py not found: {script}")
    if not transcript.strip():
        raise ValueError("A non-empty reviewed Bengali transcript is required")
    if beam <= 0 or retry_beam <= 0 or timeout_seconds <= 0:
        raise ValueError("beam, retry_beam and timeout_seconds must be positive")

    output.parent.mkdir(parents=True, exist_ok=True)
    lab = output.with_suffix(".lab")
    textgrid = output.with_suffix(".TextGrid")
    lab.write_text(transcript.strip() + "\n", encoding="utf-8")
    command = [
        python_executable, str(script), str(audio), str(lab), str(textgrid),
        "--beam", str(beam), "--retry_beam", str(retry_beam),
    ]
    try:
        completed = subprocess.run(
            command, capture_output=True, text=True, check=False,
            timeout=timeout_seconds, cwd=str(script.parent),
        )
    except subprocess.TimeoutExpired as exc:
        raise RuntimeError(f"Bengali forced alignment timed out after {timeout_seconds}s") from exc
    if completed.returncode:
        detail = (completed.stderr or completed.stdout).strip()[-3000:]
        raise RuntimeError(f"Bengali aligner failed ({completed.returncode}): {detail}")
    if not textgrid.is_file():
        raise RuntimeError("Aligner exited successfully but did not create a TextGrid")
    result = parse_textgrid(textgrid.read_text(encoding="utf-8-sig"))
    result["aligner"] = "montreal_forced_aligner_bangla"
    result["backend"] = "external_user_installed_align_py"
    result["timing_claim"] = "forced_alignment_output_requires_manual_review"
    result["transcript"] = transcript.strip()
    output.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return result


def main() -> None:
    parser = argparse.ArgumentParser(description="Run an externally installed Bengali MFA aligner.")
    parser.add_argument("audio")
    parser.add_argument("transcript", help="UTF-8 Bengali transcript text")
    parser.add_argument("--aligner-script", required=True, help="Path to the model repository's align.py")
    parser.add_argument("-o", "--output", default="bengali-alignment.json")
    parser.add_argument("--python", default=sys.executable)
    parser.add_argument("--beam", type=int, default=100)
    parser.add_argument("--retry-beam", type=int, default=400)
    parser.add_argument("--timeout", type=int, default=900)
    args = parser.parse_args()
    result = align_bengali_audio(
        args.audio, args.transcript, args.aligner_script, args.output,
        python_executable=args.python, beam=args.beam,
        retry_beam=args.retry_beam, timeout_seconds=args.timeout,
    )
    print(f"Aligned {len(result['words'])} words and {len(result['phonemes'])} phones: {args.output}")


if __name__ == "__main__":
    main()
