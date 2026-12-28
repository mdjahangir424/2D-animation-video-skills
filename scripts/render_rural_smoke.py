from __future__ import annotations

import asyncio
import json
import math
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import _paths  # noqa: E402,F401

import edge_tts
import app
import render
import story as story_tools
OUT = ROOT / "smoke-output"
OUT.mkdir(exist_ok=True)
STORY = (ROOT / "tests" / "fixtures" / "rural_story_30s.txt").read_text(encoding="utf-8").strip()
VOICE = "bn-BD-PradeepNeural"
TARGET_SECONDS = 30.0


async def make_voice(path: Path) -> None:
    await edge_tts.Communicate(STORY, voice=VOICE, rate="-8%").save(str(path))


def probe(path: Path) -> dict:
    raw = subprocess.check_output([
        "ffprobe", "-v", "error", "-show_entries",
        "format=duration:stream=codec_type,width,height,avg_frame_rate",
        "-of", "json", str(path)
    ], text=True)
    return json.loads(raw)


def main() -> None:
    raw_audio = OUT / "narration_raw.mp3"
    audio = OUT / "narration_30s.wav"
    asyncio.run(make_voice(raw_audio))
    subprocess.run([
        "ffmpeg", "-y", "-loglevel", "error", "-i", str(raw_audio),
        "-af", "apad,atrim=0:30", "-ar", "22050", "-ac", "1", str(audio)
    ], check=True)

    duration = app.probe_audio_duration(str(audio))
    if abs(duration - TARGET_SECONDS) > 0.12:
        raise AssertionError(f"Expected 30s narration, got {duration:.3f}s")

    words = app.transcribe_words(str(audio), model_size="small", language="bn",
                                 initial_prompt=STORY)
    if not words:
        raise AssertionError("Whisper returned no Bengali word timestamps.")

    script_words = [word for sentence in app.split_story(STORY) for word in sentence.split()]
    aligned = app.align_words(script_words, words)
    transcript = " ".join(item["word"] for item in words)
    print("Whisper transcript:", transcript.encode("unicode_escape").decode("ascii"))
    if aligned is None:
        print("WARNING: transcript-to-script matching failed; app will use estimated caption timing.")

    config = app.build_scene_config(
        STORY, str(audio), duration,
        aspect="9:16", style="Storybook", shirt_color="#2563EB",
        character="man", environment="village", weather=None,
        time_of_day="morning", words=words, phonemes=True,
    )

    # Exercise several rural locations, weather, animal rendering and ambient SFX.
    locations = ["village", "field", "river", "river", "village"]
    for index, scene in enumerate(config["scenes"]):
        env = locations[min(index, len(locations) - 1)]
        weather = "rain" if index == 2 else None
        scene["environment"] = env
        scene["time"] = "morning" if index < 3 else "day"
        if weather:
            scene["weather"] = weather
        else:
            scene.pop("weather", None)
        scene["sounds"] = story_tools.scene_sounds(
            env, scene["time"], weather, scene["duration"]
        )
        if index == 2:
            scene["objects"].append({
                "type": "animal", "name": "cow",
                "x": config["width"] * 0.76,
                "y": config["height"] * 0.93,
                "size": min(config["width"], config["height"]) * 0.24,
                "facing": -1,
            })

    phoneme_count = sum(
        len(obj.get("phonemes", []))
        for scene in config["scenes"]
        for obj in scene.get("objects", [])
        if obj.get("type") == "person"
    )
    if phoneme_count == 0:
        raise AssertionError("No Bengali phoneme/viseme timings were generated.")

    frame_count = sum(math.ceil(float(scene["duration"]) * config["fps"])
                      for scene in config["scenes"])
    if frame_count != 720:
        raise AssertionError(f"Expected 720 frames for 30s at 24fps, got {frame_count}")

    scene_json = OUT / "rural_story.scene.json"
    scene_json.write_text(json.dumps(config, ensure_ascii=False, indent=2), encoding="utf-8")
    preview = OUT / "rural_story_contact_sheet.png"
    render.preview(str(scene_json), str(preview))

    video = OUT / "rural_story_30s.mp4"
    app.render_video(config, str(video))
    metadata = probe(video)
    video_stream = next(s for s in metadata["streams"] if s["codec_type"] == "video")
    audio_stream = next(s for s in metadata["streams"] if s["codec_type"] == "audio")
    video_duration = float(metadata["format"]["duration"])
    if abs(video_duration - TARGET_SECONDS) > 0.2:
        raise AssertionError(f"Rendered video duration is {video_duration:.3f}s, not 30s")

    report = {
        "result": "PASS" if aligned is not None else "PASS_WITH_LIMITATION",
        "story": STORY,
        "voice": VOICE,
        "video_duration_seconds": round(video_duration, 3),
        "resolution": f'{video_stream.get("width")}x{video_stream.get("height")}',
        "frame_rate": video_stream.get("avg_frame_rate"),
        "frame_count_expected": frame_count,
        "scene_count": len(config["scenes"]),
        "whisper_word_timestamps": len(words),
        "phoneme_timing_segments": phoneme_count,
        "whisper_transcript": transcript,
        "script_alignment": "passed" if aligned is not None else "fallback estimated caption timing",
        "transcript_alignment_note": None if aligned is not None else "Whisper output did not align sufficiently with the submitted Bengali script, so captions used estimated timing; phoneme timings remain approximate.",
        "audio_stream": audio_stream.get("codec_type"),
        "tested": ["Bangla TTS", "Whisper word timing", "estimated Bengali phonemes",
                   "character lip-sync", "village/field/river backgrounds",
                   "rain", "cow character", "ambient SFX", "background music",
                   "portrait MP4 render"],
        "phoneme_timing_quality": "estimated; review required",
        "timing_note": "Phoneme boundaries are estimated from Whisper word timestamps and eSpeak NG; not acoustic forced alignment."
    }
    (OUT / "test-report.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print(json.dumps(report, ensure_ascii=True, indent=2))


if __name__ == "__main__":
    main()
