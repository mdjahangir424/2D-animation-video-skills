#!/usr/bin/env python3
"""Turn a plain dialogue script into a scene file and video.

    রাহিম = boy                      cast (before or inside scenes)
    @ field | morning | rain         new scene: place, time, weather
    + goat                           animal in this scene
    * cow                            sound effect here
    ~ sad                            music: calm, happy, sad or none
    সকালে রাহিম মাঠে গেল।              narration (caption)
    রাহিম (happy, wave): মা, আসছি!      dialogue (caption)
    মা: এসো। {voice/ma1.wav}           optional recorded voice for a line
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[0]))
import _paths  # noqa: E402,F401  (adds the project folders)

import argparse
import json
import math
import re
import subprocess
import sys
import tempfile
from pathlib import Path

import render
import sfx
import tts
from animals import NAMES as ANIMALS
from characters import EXPRESSIONS, HOLDABLE, POSES, PRESETS
from environments import NAMES as ENVIRONMENTS, OUTDOOR
from weather import TIMES, WEATHER
from acting_planner import infer_emotion, infer_scene_mood, plan_beat
from cinematography import choose_shot, classify_beat, conversation_partner, gaze_offset
from interaction_planner import KINDS as INTERACTION_KINDS, infer_interaction, plan_interaction
from group_acting import GROUP_KINDS, infer_group_action, plan_group_action
from background_acting import infer_background_reaction, plan_background_reaction
from crowd_intelligence import plan_crowd_behavior
from reaction_intelligence import SUPPORTED_EMOTIONS, plan_character_reaction
from emotional_acting import plan_emotional_performance
from continuity_audit import audit_story_continuity

FPS = 24
NARRATORS = ("বর্ণনা", "narrator")
LEAD, GAP, TAIL = 0.6, 0.25, 0.6


class ScriptError(ValueError):
    pass


def parse(text):
    """Return (cast, scenes); every problem is reported with its line number."""
    cast, scenes = {}, []

    def fail(number, message):
        raise ScriptError(f"Line {number}: {message}")

    def scene():
        if not scenes:
            scenes.append({"env": "park", "time": "day", "weather": None, "animals": [], "beats": []})
        return scenes[-1]

    for number, raw in enumerate(text.splitlines(), 1):
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        if line.startswith("@"):
            new = {"env": "park", "time": "day", "weather": None, "animals": [], "beats": []}
            words = [w.strip().lower() for w in line[1:].split("|") if w.strip()]
            # "night" is both a place and a time: it is a time when another place is named.
            has_place = any(w in ENVIRONMENTS and w != "night" for w in words)
            for word in words:
                if word == "night" and has_place:
                    new["time"] = word
                elif word in ENVIRONMENTS:
                    new["env"] = word
                elif word in TIMES:
                    new["time"] = word
                elif word in WEATHER:
                    new["weather"] = word
                else:
                    fail(number, f"unknown place, time or weather '{word}'")
            scenes.append(new)
        elif line.startswith("~"):
            mood = line[1:].strip().lower()
            if mood != "none" and mood not in sfx.MOODS:
                fail(number, f"unknown music '{mood}'; choose from {', '.join(sfx.MOODS)}, none")
            scene()["mood"] = mood
        elif line.startswith("+"):
            name = line[1:].strip().lower()
            if name not in ANIMALS:
                fail(number, f"unknown animal '{name}'; choose from {', '.join(ANIMALS)}")
            scene()["animals"].append(name)
        elif line.startswith("*"):
            name = line[1:].strip().lower()
            if name not in sfx.NAMES:
                fail(number, f"unknown sound '{name}'; choose from {', '.join(sfx.NAMES)}")
            scene()["beats"].append({"sound": name})
        elif re.fullmatch(r"[^:=]+=\s*\w+", line):
            name, preset = (part.strip() for part in line.split("=", 1))
            if preset not in PRESETS:
                fail(number, f"unknown character type '{preset}'; choose from {', '.join(PRESETS)}")
            cast[name] = preset
        else:
            voice = None
            match = re.search(r"\{([^{}]+)\}\s*$", line)
            if match:
                voice, line = match.group(1).strip(), line[:match.start()].strip()
            speaker, mods = None, []
            match = re.match(r"^([^:()]{1,30}?)\s*(?:\(([^)]*)\))?\s*:\s*(.+)$", line)
            if match and (match.group(1) in cast or match.group(1) in NARRATORS):
                speaker, words = match.group(1), match.group(3)
                mods = [m.strip().lower() for m in (match.group(2) or "").split(",") if m.strip()]
                if speaker in NARRATORS:
                    speaker = None
            elif match and len(match.group(1).split()) <= 2:
                fail(number, f"'{match.group(1)}' is not in the cast; add a line like '{match.group(1)} = boy'")
            else:
                words = line
            for mod in mods:
                if not (mod in EXPRESSIONS or mod in POSES or mod in ("closeup", "medium", "two_shot", "over_shoulder", "jump", "sit", "stand", "reaction", "insert", "closing")
                        or mod in INTERACTION_KINDS or mod in GROUP_KINDS or mod == "background_react"
                        or (mod.startswith("hold ") and mod[5:] in HOLDABLE)):
                    fail(number, f"unknown direction '{mod}'")
            scene()["beats"].append({"speaker": speaker, "text": words, "mods": mods, "voice": voice, "line": number})

    scenes = [s for s in scenes if s["beats"]]
    if not scenes:
        raise ScriptError("The script has no dialogue or narration.")
    return cast, scenes


def _length(path):
    return float(subprocess.check_output(["ffprobe", "-v", "error", "-show_entries", "format=duration",
                                          "-of", "csv=p=0", str(path)], text=True))


def scene_sounds(env, time, weather, duration, written=(), animals=()):
    """Natural sound of a place, added unless the script already names it."""
    wet = weather in ("rain", "storm")
    outdoor = env in OUTDOOR
    wanted = []
    if outdoor and wet:
        wanted.append(("rain", 0.45))
    if outdoor and (env == "night" or time == "night"):
        wanted.append(("crickets", 0.35))
    elif outdoor and not wet and env in ("park", "village", "field", "forest", "river"):
        wanted.append(("birds", 0.5))
    if env in ("river", "beach"):
        wanted.append(("water", 0.8))
    if outdoor and (env in ("field", "forest", "beach", "city", "market") or weather in ("storm", "leaves", "snow")):
        wanted.append(("wind", 0.3))
    night = env == "night" or time == "night"
    if outdoor and env in ("park", "village", "forest", "river", "field", "market"):
        wanted.append(("leaves", 0.22 if not night else 0.14))
    if outdoor and night and not wet and env in ("village", "field", "river"):
        wanted.append(("frogs", 0.25))
    if env == "market":
        wanted.append(("crowd", 0.4))
    if env == "city":
        wanted.append(("traffic", 0.3))
    sounds = [{"at": 0, "name": name, "duration": duration, "volume": volume, "auto": True}
              for name, volume in wanted if name not in written]
    if outdoor and not wet:  # one-off calls, spread so they do not pile up
        calls = []
        if night and env in ("village", "forest", "field"):
            calls.append(("owl", 2.6, 0.3))
        if env == "village" and time == "morning":
            calls.append(("rooster", 0.4, 0.4))
        if env == "river":
            calls.append(("splash", 1.8, 0.35))
        for i, animal in enumerate(animals):
            if animal in sfx.NAMES:
                calls.append((animal, 1.2 + 1.7 * i, 0.4))
        sounds += [{"at": at, "name": name, "volume": volume, "auto": True}
                   for name, at, volume in calls if at < duration - 0.5 and name not in written]
    if outdoor and weather == "storm":
        sounds += [{"at": at, "name": "thunder", "volume": 0.7, "auto": True}
                   for at in (x * 3.2 for x in range(int(duration / 3.2) + 1)) if at < duration]
    return sounds


def _story_shot(beat, beat_index=0, beat_count=1):
    """Choose framing while preserving explicit author-directed shot choices."""
    return choose_shot(beat, beat_index, beat_count)


def _append_shot(shots, at, shot, target=None, target2=None, beat_type=None):
    """Add a shot only when framing, subject, or beat purpose changes."""
    previous = shots[-1] if shots else None
    if (previous and previous.get("shot") == shot and previous.get("target") == target
            and previous.get("target2") == target2 and previous.get("beat_type") == beat_type):
        return
    item = {"at": round(float(at), 3), "shot": shot}
    if target and shot != "wide":
        item["target"] = target
    if target2:
        item["target2"] = target2
    if beat_type:
        item["beat_type"] = beat_type
    if shot == "closeup":
        item["push"] = 0.06
    shots.append(item)


def build(text, portrait=False, base=None, workdir=None, speak=None,
          voice_for_speaker=None, voice_for_beat=None):
    """Compile a script to a renderer config. Voice files are read relative to `base`.

    `speak(text, preset, path)` creates voice files; `voice_for_speaker` may
    additionally route each line by its character speaker ID.
    """
    cast, parsed = parse(text)
    made = set()
    if speak or voice_for_speaker or voice_for_beat:
        folder = Path(tempfile.mkdtemp(prefix="voices_"))
        for beat in (b for s in parsed for b in s["beats"] if "text" in b and not b["voice"]):
            path = folder / f"line{len(made)}.mp3"
            mods = beat.get("mods", [])
            explicit_emotion = next((m for m in mods if m in ("happy", "sad", "angry", "surprised")), None)
            emotion = (explicit_emotion or infer_emotion(beat["text"]) or "neutral") if beat.get("speaker") else "neutral"
            if voice_for_beat:
                voice_for_beat(beat["text"], cast.get(beat["speaker"]), path,
                               beat.get("speaker"), emotion)
            elif voice_for_speaker:
                voice_for_speaker(beat["text"], cast.get(beat["speaker"]), path, beat.get("speaker"))
            else:
                speak(beat["text"], cast.get(beat["speaker"]), path)
            beat["voice"] = str(path)
            made.add(str(path))
    width, height = (720, 1280) if portrait else (1280, 720)
    voices, scenes, offset = [], [], 0.0
    # Recorded lip-sync only works for a character whose every line has a recording.
    unvoiced = {b["speaker"] for s in parsed for b in s["beats"] if b.get("speaker") and not b.get("voice")}
    # Preserve the original stage order (first speaking appearance) across the
    # whole story. Cast declarations may be in a different order from dialogue.
    stage_order = list(dict.fromkeys(
        b["speaker"] for source in parsed for b in source["beats"] if b.get("speaker")
    ))
    stage_order.extend(name for name in cast if name not in stage_order)
    for index, source in enumerate(parsed):
        people = list(dict.fromkeys(b["speaker"] for b in source["beats"] if b.get("speaker")))
        if len(people) > 4:
            raise ScriptError(f"Scene {index + 1} has {len(people)} speakers; use at most 4.")
        # Stage slots are based on the complete cast, not only this scene's speakers.
        # A recurring character therefore keeps the same screen position and scale
        # when the story moves to a new scene or another character joins the dialogue.
        size = min(height * (0.46 if portrait else 0.55),
                   width / ((len(stage_order) + 1) * 0.5))
        floor = height * (0.80 if portrait else 0.84)
        # Silent cast members are opt-in: only stage them when a beat explicitly
        # requests background reactions, preserving legacy scene composition otherwise.
        background_people = ([name for name in cast if name not in people]
                             if any("background_react" in beat.get("mods", []) for beat in source["beats"])
                             else [])
        actors = {}
        for name in people + background_people:
            slot = stage_order.index(name)
            x = width * (slot + 1) / (len(stage_order) + 1)
            is_background = name in background_people
            actor = {"type": "person", "name": name, "character_id": name,
                     "speaker_id": None if is_background else name,
                     "preset": cast[name], "x": x,
                     "y": floor - (height * 0.012 if is_background else 0),
                     "size": size * (0.72 if is_background else 1.0),
                     "facing": 1 if x <= width / 2 else -1, "speaking": [], "mouth_text": [], "actions": []}
            if is_background:
                actor["role"] = "background"
            actors[name] = actor
        objects = list(actors.values())
        for i, animal in enumerate(source["animals"]):
            side = 0.09 + 0.14 * (i // 2)
            x = width * (side if i % 2 == 0 else 1 - side)
            size_of = min(width, height) * (0.33 if animal == "cow" else 0.24)  # a cow is big
            x = min(max(x, size_of * 0.66), width - size_of * 0.66)  # never cut off at the edge
            objects.append({"type": "animal", "name": animal, "x": x, "y": height * 0.93,
                            "size": size_of, "facing": 1 if x < width / 2 else -1})
        captions, shots, sounds, interactions, group_actions, background_reactions, crowd_behaviors, character_reactions, emotional_performances = [], [], [], [], [], [], [], [], []
        t = LEAD
        for beat_index, beat in enumerate(source["beats"]):
            if "sound" in beat:
                sounds.append({"at": t, "name": beat["sound"]})
                continue
            seconds = max(1.8, 0.42 * len(beat["text"].split()) + 0.9)
            if beat["voice"]:
                if base is None and beat["voice"] not in made:
                    raise ScriptError(f"Line {beat['line']}: voice files are not available here.")
                path = Path(base or ".") / beat["voice"]
                if not path.is_file():
                    raise ScriptError(f"Line {beat['line']}: voice file not found: {path}")
                seconds = _length(path)
                voices.append((offset + t, path))
            start, end = round(t, 3), round(t + seconds, 3)
            speaker, mods = beat["speaker"], beat["mods"]
            beat_type = classify_beat(beat, beat_index, len(source["beats"]))
            shot = _story_shot(beat, beat_index, len(source["beats"]))
            partner = conversation_partner(speaker, beat_index, source["beats"], people)
            target2 = None
            shot_target = speaker
            # Explicit reaction cuts show the listener; inferred emotional
            # reactions stay on the speaking character to preserve the acting.
            if "reaction" in mods and partner:
                shot_target = partner
            if shot in ("two_shot", "over_shoulder"):
                others = [name for name in people if name != speaker]
                if not others:
                    raise ScriptError(f"Line {beat['line']}: {shot} requires at least two characters in the scene.")
                target2 = others[0]
            _append_shot(shots, start, shot, shot_target if shot != "wide" else None,
                         target2, beat_type if beat_type in ("reaction", "insert", "closing") else None)
            if speaker:
                actor = actors[speaker]
                actor["speaking"].append([start, end])
                actor["mouth_text"].append([start, end, beat["text"]])
                cues = plan_beat(beat["text"], mods)
                action = {"at": start, "arm_pose": cues["arm_pose"], "expression": cues["expression"]}
                explicit_emotion = next((mod for mod in mods if mod in EXPRESSIONS), None)
                reaction_emotion = (
                    explicit_emotion if explicit_emotion in SUPPORTED_EMOTIONS
                    else None if explicit_emotion
                    else infer_emotion(beat["text"])
                )
                emotional_performance = (
                    plan_emotional_performance(speaker, reaction_emotion, start,
                                               duration=min(2.0, max(0.5, end - start)))
                    if reaction_emotion in SUPPORTED_EMOTIONS else None
                )
                if emotional_performance:
                    emotional_performances.append({key: value for key, value in emotional_performance.items() if key != "actions"})
                    action.update({key: value for key, value in emotional_performance["actions"][0].items()
                                   if key != "arm_pose"})
                if partner and reaction_emotion in SUPPORTED_EMOTIONS:
                    reaction = plan_character_reaction(
                        partner, speaker, reaction_emotion, start,
                        duration=min(2.0, max(0.5, end - start)),
                        listener_x=actors[partner]["x"], speaker_x=actor["x"],
                    )
                    character_reactions.append(reaction)
                    actors[partner]["actions"] += reaction["actions"][partner]
                if partner:
                    action["look"] = gaze_offset(actor["x"], actors[partner]["x"])
                    # Everyone on stage turns to whoever is talking, not just the partner.
                    for other in people:
                        if other != speaker:
                            actors[other]["actions"].append({
                                "at": start, "blend": 0.4,
                                "look": gaze_offset(actors[other]["x"], actor["x"]),
                            })
                interaction_kind = next((mod for mod in mods if mod in INTERACTION_KINDS), None)
                interaction_kind = interaction_kind or infer_interaction(beat["text"])
                if interaction_kind:
                    if not partner:
                        raise ScriptError(
                            f"Line {beat['line']}: {interaction_kind} requires another character in the scene."
                        )
                    event = plan_interaction(
                        interaction_kind, speaker, partner, start,
                        duration=min(2.0, max(0.4, end - start)),
                        initiator_x=actor["x"], partner_x=actors[partner]["x"],
                    )
                    interactions.append(event)
                    action.update(event["actions"][speaker])
                    actors[partner]["actions"] += [
                        event["actions"][partner],
                        {"at": event["end"], "arm_pose": "swing"},
                    ]
                group_kind = next((mod for mod in mods if mod in GROUP_KINDS), None)
                # A background_react line directs silent supporting cast; do not
                # also infer a separate group event from the same collective phrase.
                if not group_kind and "background_react" not in mods:
                    group_kind = infer_group_action(beat["text"])
                if group_kind:
                    if len(people) < 2:
                        raise ScriptError(
                            f"Line {beat['line']}: {group_kind} requires at least two characters in the scene."
                        )
                    group_event = plan_group_action(
                        group_kind, people, speaker, start,
                        duration=min(2.5, max(0.5, end - start)),
                        positions={name: actors[name]["x"] for name in people},
                    )
                    group_actions.append(group_event)
                    action.update(group_event["actions"][speaker])
                    for participant in people:
                        if participant == speaker:
                            continue
                        actors[participant]["actions"] += [
                            group_event["actions"][participant],
                            {"at": group_event["end"], "arm_pose": "swing"},
                        ]
                if "background_react" in mods:
                    if not background_people:
                        raise ScriptError(
                            f"Line {beat['line']}: background_react requires at least one silent cast member in the scene."
                        )
                    reaction_kind = infer_background_reaction(beat["text"]) or "attention"
                    event = plan_background_reaction(
                        reaction_kind, background_people, speaker, start,
                        duration=min(2.5, max(0.5, end - start)),
                        positions={name: actors[name]["x"] for name in background_people + [speaker]},
                    )
                    background_reactions.append(event)
                    crowd_event = plan_crowd_behavior(
                        background_people, speaker, start,
                        duration=min(2.5, max(0.5, end - start)),
                        positions={name: actors[name]["x"] for name in background_people + [speaker]},
                        seed=f"{index}:{beat_index}",
                    )
                    crowd_behaviors.append(crowd_event)
                    for participant in background_people:
                        actors[participant]["actions"] += [
                            event["actions"][participant],
                            *crowd_event["behaviors"][participant]["actions"],
                            {"at": event["end"], "arm_pose": "swing", "expression": "neutral"},
                        ]
                if "head_nod" in cues:
                    action["head_nod"] = cues["head_nod"]
                for mod in mods:
                    if mod in EXPRESSIONS:
                        action["expression"] = mod
                    elif mod in POSES:
                        action["arm_pose"] = mod
                    elif mod in ("sit", "stand"):
                        action["sit"] = mod == "sit"
                    elif mod == "jump":
                        action["jump"] = 0.2
                    elif mod.startswith("hold "):
                        action["hold"] = mod[5:]
                actor["actions"] += ([action, *emotional_performance["actions"][1:]]
                                      if emotional_performance else [action, {"at": end, "arm_pose": "swing"}])
                if speaker not in unvoiced:
                    actor["lip_sync"] = True
            # Spoken lines are captions: every speaker is framed close, where a bubble
            # above the head would leave the picture.
            caption = {"start": start, "end": end, "text": beat["text"]}
            if speaker:
                # Stable machine-readable attribution for later alignment and
                # multi-speaker QA; emotion mirrors the expression actually used.
                caption["speaker_id"] = speaker
                caption["speaker"] = speaker
                caption["emotion"] = action["expression"]
            else:
                caption["speaker_id"] = None
                caption["speaker"] = "narrator"
                caption["emotion"] = "neutral"
            captions.append(caption)
            t += seconds + GAP
        duration = math.ceil((t - GAP + TAIL) * FPS) / FPS
        sounds += scene_sounds(source["env"], source["time"], source["weather"], duration,
                               {sound["name"] for sound in sounds}, source["animals"])
        mood = infer_scene_mood(
            [beat.get("text", "") for beat in source["beats"] if "text" in beat],
            source.get("mood"),
        )
        scene = {"duration": duration, "mood": mood, "environment": source["env"], "time": source["time"],
                 "transition": {"type": "fade" if index == 0 else "crossfade", "duration": 0.4},
                 "objects": objects, "captions": captions, "shots": shots, "sounds": sounds,
                 "interactions": interactions, "group_actions": group_actions,
                 "background_reactions": background_reactions, "crowd_behaviors": crowd_behaviors,
                 "character_reactions": character_reactions,
                 "emotional_performances": emotional_performances}
        if source["weather"]:
            scene["weather"] = source["weather"]
        scenes.append(scene)
        offset += duration

    cfg = {"width": width, "height": height, "fps": FPS, "auto_foley": True, "scenes": scenes}
    if voices:
        track = Path(workdir or tempfile.mkdtemp(prefix="story_")) / "voices.wav"
        cmd = ["ffmpeg", "-y", "-loglevel", "error"]
        for _, path in voices:
            cmd += ["-i", str(path)]
        delayed = "".join(f"[{i}:a]adelay={round(at * 1000)}:all=1[v{i}];" for i, (at, _) in enumerate(voices))
        inputs = "".join(f"[v{i}]" for i in range(len(voices)))
        subprocess.run(cmd + ["-filter_complex", f"{delayed}{inputs}amix=inputs={len(voices)}:normalize=0[a]",
                              "-map", "[a]", str(track.resolve())], check=True)
        cfg["audio"] = str(track.resolve())
    render.validate(cfg)
    cfg["continuity_audit"] = audit_story_continuity(scenes)
    return cfg


def main(argv=None):
    parser = argparse.ArgumentParser(description="Make a video from a dialogue script.")
    parser.add_argument("script")
    parser.add_argument("output", help="video.mp4, scene.json, or sheet.png for a preview")
    parser.add_argument("--portrait", action="store_true", help="9:16 instead of 16:9")
    parser.add_argument("--music", help="background music file")
    parser.add_argument("--voice", action="store_true",
                        help="speak unrecorded lines with online Bangla voices (uses assigned personal voices when configured)")
    args = parser.parse_args(argv)
    script, output = Path(args.script), Path(args.output)
    with tempfile.TemporaryDirectory(prefix="story_") as work:
        work = Path(work)
        keep = output.suffix == ".json"
        voice_router = None
        if args.voice:
            def voice_router(line, preset, path, speaker, emotion):
                import voice_profiles
                profile = voice_profiles.profile_for_speaker(speaker)
                return tts.synthesize_with_profile(
                    line, preset, path, profile=profile, emotion=emotion)
        cfg = build(script.read_text(encoding="utf-8-sig"), args.portrait, script.resolve().parent,
                    output.resolve().parent if keep else work,
                    tts.synthesize if args.voice else None,
                    voice_for_beat=voice_router)
        if args.music:
            cfg["music"] = str(Path(args.music).resolve())
        config = output if keep else work / "scene.json"
        config.write_text(json.dumps(cfg, ensure_ascii=False, indent=2), encoding="utf-8")
        if output.suffix == ".png":
            render.preview(str(config), str(output))
        elif not keep:
            render.main(str(config), str(output))


if __name__ == "__main__":
    try:
        main()
    except (ValueError, OSError, subprocess.CalledProcessError) as exc:
        sys.exit(f"Story error: {exc}")
