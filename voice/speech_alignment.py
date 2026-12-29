"""Bangla speech transcription and estimated phoneme timing.

Word boundaries come from Whisper. Phoneme boundaries are duration-weighted
estimates inside each word using eSpeak NG Bengali G2P output; they are not
acoustic forced alignment. Review the resulting timeline before production.
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import _paths  # noqa: E402,F401  (adds the project folders)

import argparse
import json
import math
import os
from pathlib import Path
from typing import Callable, Iterable


# Approximate relative durations for phones when acoustic phone boundaries
# are unavailable. These weights improve on equal splitting, but are not
# measurements of the actual speaker's articulation.
_VOWELS = set("aeiouyɐɑɒæɛɜɪɔɵœʊʌɨɯɤ")
_STOPS = set("pbtdʈɖcɟkgqɡ")
_FRICATIVES = set("fvsʃʒxzθðhɸβçxɣ")
_NASALS = set("mnɲŋɳɴ")
_APPROXIMANTS = set("wjɹɾrlʋ")


def phoneme_duration_weight(phone: str) -> float:
    """Return a conservative relative duration weight for one IPA phone."""
    value = str(phone).strip().lower().replace("͡", "")
    if not value:
        return 1.0
    # Affricates contain a stop plus a fricative and usually need more visual
    # time than a plain stop. Treat common Bengali affricates as one phone.
    if value in {"tʃ", "dʒ", "tʃʰ", "dʒʱ"} or (
        len(value) > 1 and value[0] in _STOPS and any(c in _FRICATIVES for c in value[1:])
    ):
        return 1.25
    base = next((c for c in value if c not in "ʰʱːˑ̪̯̤̥̃"), value[0])
    if base in _VOWELS:
        return 1.35
    if base in _FRICATIVES:
        return 1.12
    if base in _STOPS:
        return 0.78
    if base in _NASALS:
        return 0.98
    if base in _APPROXIMANTS:
        return 1.02
    return 1.0


def build_phoneme_timeline(
    words: Iterable[dict], phonemize: Callable[[str], str]
) -> list[dict]:
    """Allocate word duration across phones using relative articulation weights.

    Each word dict must contain start, end, and word. The phonemizer returns
    space-separated IPA phones for one Bengali word. Gaps between words remain
    gaps (the renderer displays REST there).
    """
    timeline: list[dict] = []
    # Whisper segments are normally chronological, but injected transcripts and
    # VAD edge cases can arrive out of order. Normalize first so the renderer
    # always receives a monotonic timeline.
    normalized = []
    for item in words:
        try:
            raw_start, raw_end = float(item["start"]), float(item["end"])
        except (KeyError, TypeError, ValueError):
            continue
        if not math.isfinite(raw_start) or not math.isfinite(raw_end):
            continue
        start = max(0.0, raw_start)
        end = max(start, raw_end)
        token = str(item.get("word", "")).strip()
        if token and end > start:
            normalized.append((start, end, token, item.get("speaker_id"), item.get("word_id")))
    normalized.sort(key=lambda entry: (entry[0], entry[1]))

    previous_end = 0.0
    for word_index, (start, end, token, speaker_id, supplied_word_id) in enumerate(normalized, start=1):
        phones = [p for p in phonemize(token).strip().split() if p]
        if not phones:
            continue

        weights = [phoneme_duration_weight(phone) for phone in phones]
        total_weight = sum(weights)
        duration = end - start
        cursor = start
        cumulative_weight = 0.0
        for index, (phone, weight) in enumerate(zip(phones, weights)):
            cumulative_weight += weight
            phone_start = max(cursor, previous_end)
            phone_end = (
                end if index == len(phones) - 1
                else start + duration * cumulative_weight / total_weight
            )
            # Overlapping word timestamps are clipped to the previous phone;
            # never emit zero-length, reversed, or overlapping intervals.
            phone_end = min(end, phone_end)
            if phone_end <= phone_start:
                cursor = max(cursor, phone_end)
                continue
            timeline.append({
                "phone_id": f"phone-{word_index:04d}-{index + 1:04d}",
                "word_id": str(supplied_word_id or f"word-{word_index:04d}"),
                "start": round(phone_start, 4),
                "end": round(phone_end, 4),
                "phoneme": phone,
                "word": token,
                "speaker_id": str(speaker_id) if speaker_id is not None else None,
                "timing_source": "estimated",
            })
            previous_end = phone_end
            cursor = phone_end
    return timeline


def setup_espeak() -> None:
    """Use the eSpeak NG from the espeakng-loader package when none is installed."""
    if os.environ.get("PHONEMIZER_ESPEAK_LIBRARY"):
        return
    try:
        import espeakng_loader
        from phonemizer.backend.espeak.wrapper import EspeakWrapper
    except ImportError:
        return
    if EspeakWrapper._ESPEAK_LIBRARY:
        return
    from phonemizer.backend import EspeakBackend
    if EspeakBackend.is_available():  # keep a system installation
        return
    os.environ.setdefault("ESPEAK_DATA_PATH", espeakng_loader.get_data_path())
    EspeakWrapper.set_library(espeakng_loader.get_library_path())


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

    setup_espeak()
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
    word_count = len(words)
    timed_word_count = sum(
        1 for word in words
        if any(
            phone["word"] == str(word.get("word", "")).strip()
            and phone["start"] < float(word.get("end", 0))
            and phone["end"] > max(0.0, float(word.get("start", 0)))
            for phone in timeline
        )
    )
    coverage = timed_word_count / word_count if word_count else 0.0
    language_probability = getattr(info, "language_probability", None)
    quality_warnings = []
    if not words:
        quality_warnings.append("No word timestamps were returned; check audio clarity and speech detection.")
    if coverage < 0.7:
        quality_warnings.append("Fewer than 70% of recognized words received phoneme timings; review the transcript and eSpeak output.")
    if language_probability is not None and language_probability < 0.6:
        quality_warnings.append("Bengali language confidence is low; verify the transcript before rendering.")
    return {
        "language": getattr(info, "language", "bn"),
        "language_probability": language_probability,
        "alignment_quality": {
            "word_count": word_count,
            "words_with_phonemes": timed_word_count,
            "phoneme_count": len(timeline),
            "word_coverage": round(coverage, 3),
            "warnings": quality_warnings,
        },
        "text": " ".join(item["word"] for item in words).strip(),
        "words": words,
        "phonemes": timeline,
        "timing_method": "Whisper word timestamps + duration-weighted interpolated eSpeak NG Bengali phonemes",
        "timing_warning": (
            "Phoneme boundaries are estimated from word timestamps and generic "
            "phone-duration weights. This is not acoustic forced alignment; "
            "speaker-specific timing and Bengali pronunciation may differ. "
            "Review and correct timings for production-quality lip-sync."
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
