"""Bangla speech transcription and estimated phoneme timing.

Word boundaries come from Whisper. Phoneme boundaries are interpolated within
each word using eSpeak NG's Bengali G2P output; they are estimates, not a
true acoustic forced alignment. Review the resulting timeline before use.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Callable, Iterable


def build_phoneme_timeline(
    words: Iterable[dict], phonemize: Callable[[str], str]
) -> list[dict]:
    """Interpolate phoneme intervals inside Whisper word timestamps.

    Each word dict must contain start, end, and word. The phonemizer returns
    space-separated IPA phones for one Bengali word.
    """
    timeline: list[dict] = []
    previous_end = 0.0
    for item in words:
        start = max(0.0, float(item["start"]))
        end = max(start, float(item["end"]))
        token = str(item["word"]).strip()
        if not token or end <= start:
            continue
        phones = [p for p in phonemize(token).strip().split() if p]
        if not phones:
            continue
        duration = end - start
        step = duration / len(phones)
        for index, phone in enumerate(phones):
            phone_start = start + index * step
            phone_end = end if index == len(phones) - 1 else start + (index + 1) * step
            # Keep the emitted timeline ordered even if an ASR model overlaps words.
            phone_start = max(phone_start, previous_end)
            if phone_end <= phone_start:
                continue
            timeline.append({
                "start": round(phone_start, 4),
                "end": round(phone_end, 4),
                "phoneme": phone,
                "word": token,
            })
            previous_end = phone_end
    return timeline


def transcribe_and_align(
    audio_path: str,
    model_size: str = "small",
    device: str = "auto",
    compute_type: str = "int8",
) -> dict:
    """Transcribe Bengali audio with word timestamps and estimate phone timing."""
    try:
        from faster_whisper import WhisperModel
    except ImportError as exc:
        raise RuntimeError(
            "Install optional speech dependencies: pip install -r requirements-speech.txt"
        ) from exc
    try:
        from phonemizer import phonemize as phonemizer_phonemize
        from phonemizer.separator import Separator
    except ImportError as exc:
        raise RuntimeError(
            "Install optional speech dependencies: pip install -r requirements-speech.txt"
        ) from exc

    model = WhisperModel(model_size, device=device, compute_type=compute_type)
    segments, info = model.transcribe(
        audio_path, language="bn", word_timestamps=True, vad_filter=True
    )
    words = []
    for segment in segments:
        for item in (segment.words or []):
            if item.start is None or item.end is None:
                continue
            words.append({
                "start": float(item.start),
                "end": float(item.end),
                "word": item.word.strip(),
            })

    def phonemize_word(word: str) -> str:
        result = phonemizer_phonemize(
            [word],
            language="bn",
            backend="espeak",
            separator=Separator(phone=" ", word=" | "),
            strip=True,
            preserve_punctuation=False,
            with_stress=False,
        )
        return result[0] if result else ""

    timeline = build_phoneme_timeline(words, phonemize_word)
    return {
        "language": getattr(info, "language", "bn"),
        "language_probability": getattr(info, "language_probability", None),
        "text": " ".join(item["word"] for item in words).strip(),
        "words": words,
        "phonemes": timeline,
        "timing_method": "Whisper word timestamps + interpolated eSpeak NG Bengali phonemes",
        "timing_warning": (
            "Phoneme boundaries are estimated uniformly inside each word. "
            "This is not acoustic forced alignment; review and correct timings "
            "for production-quality lip-sync."
        ),
    }


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Transcribe Bangla speech and create an estimated phoneme timeline."
    )
    parser.add_argument("audio", help="Input audio file (WAV/MP3/M4A supported by FFmpeg)")
    parser.add_argument("-o", "--output", default="speech_alignment.json")
    parser.add_argument("--model", default="small", help="faster-whisper model size")
    parser.add_argument("--device", default="auto", help="auto, cpu, or cuda")
    parser.add_argument("--compute-type", default="int8")
    args = parser.parse_args()

    source = Path(args.audio)
    if not source.is_file():
        parser.error(f"Audio file not found: {source}")
    result = transcribe_and_align(
        str(source), model_size=args.model, device=args.device,
        compute_type=args.compute_type,
    )
    Path(args.output).write_text(
        json.dumps(result, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    print(f"Saved {len(result['words'])} words and "
          f"{len(result['phonemes'])} estimated phonemes to {args.output}")
    print(result["timing_warning"])


if __name__ == "__main__":
    main()
