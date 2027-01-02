"""Deterministic story-beat acting planner for Bengali and English dialogue.

This is a local, dependency-free first layer for the next-generation planner.
It deliberately returns conservative cues: explicit script directions always win,
and ambiguous text falls back to the existing neutral acting defaults.
"""
from __future__ import annotations

import re

# Match longer phrases before short fragments to reduce accidental matches.
_EMOTIONS = {
    "sad": ("মন খারাপ", "কষ্ট পেল", "কাঁদতে", "কান্না", "দুঃখ", "বিষণ্ণ", "হারিয়ে", "হারাল", "কাঁদ", "sad", "cry", "sorry"),
    "angry": ("রেগে", "রাগ হলো", "রাগে", "ধমক", "চিৎকার", "অন্যায়", "angry", "furious", "shut up"),
    "surprised": ("হঠাৎ", "অবাক", "ও মা", "আরে!", "কী!", "বিস্ময়", "চমকে", "ভূত", "surprise", "suddenly", "wow"),
    "happy": ("খুশি", "আনন্দ", "হাসল", "হেসে", "সাবাশ", "বাহ!", "জিতে", "জিতেছে", "ধন্যবাদ", "happy", "glad", "great"),
}

_POSES = {
    "wave": ("সালাম", "নমস্কার", "বিদায়", "আসসালাম", "হ্যালো", "hello", "goodbye", "bye"),
    "point": ("ওইদিকে", "ওখানে", "দেখো", "দেখ", "সামনে", "এই যে", "look", "there"),
    "think": ("ভাবছে", "ভাবছি", "কেন", "কীভাবে", "কি করে", "বুঝতে", "মনে হয়", "think", "why"),
    "cheer": ("সাবাশ", "জিতেছে", "জিতেছি", "জয়", "বাহ!", "অভিনন্দন", "hooray", "congratulations"),
    "shrug": ("জানি না", "বুঝি না", "কী আর", "কি আর", "পারব না", "don't know", "no idea"),
    "clap": ("হাততালি", "তালি দাও", "তালি দিল", "applause", "clap"),
}


def _has(text: str, phrases: tuple[str, ...]) -> bool:
    folded = re.sub(r"\s+", " ", str(text).casefold())
    return any(phrase.casefold() in folded for phrase in phrases)


def infer_emotion(text: str) -> str | None:
    """Infer one high-confidence facial emotion, or None when evidence is weak."""
    for emotion in ("sad", "angry", "surprised", "happy"):
        if _has(text, _EMOTIONS[emotion]):
            return emotion
    return None


def infer_pose(text: str) -> str | None:
    """Infer a simple gesture from explicit lexical cues, or None."""
    for pose, phrases in _POSES.items():
        if _has(text, phrases):
            return pose
    return None


def plan_beat(text: str, explicit_mods=()) -> dict:
    """Return safe acting cues while preserving explicit script directions."""
    mods = set(explicit_mods)
    explicit_emotion = next((m for m in ("smile", "happy", "neutral", "sad", "angry", "surprised") if m in mods), None)
    explicit_pose = next((m for m in ("swing", "idle", "wave", "hands_on_hips", "point", "think", "cheer", "shrug", "explain", "clap") if m in mods), None)
    emotion = explicit_emotion or infer_emotion(text)
    # Being happy shows on the face; both arms go up only for real celebration words.
    pose = explicit_pose or infer_pose(text) or "explain"
    cues = {"expression": emotion or "smile", "arm_pose": pose, "source": "explicit" if explicit_emotion or explicit_pose else "inferred"}
    if _has(text, ("হ্যাঁ", "ঠিক বলেছ", "ঠিক আছে", "সম্মতি", "yes", "okay", "correct")):
        cues["head_nod"] = 0.045
    return cues


def infer_scene_mood(texts, explicit_mood: str | None = None) -> str:
    """Infer a scene soundtrack mood conservatively; explicit mood takes priority."""
    if explicit_mood:
        return explicit_mood
    combined = " ".join(map(str, texts))
    emotion = infer_emotion(combined)
    return {"sad": "sad", "angry": "calm", "surprised": "happy", "happy": "happy"}.get(emotion, "calm")
