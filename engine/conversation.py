"""Conversation behaviour for people sharing a scene.

Added at render time, so story scripts and hand-written JSON scenes both get it:
listeners turn to the speaker, the speaker addresses the person they answer,
nods with the sentence while keeping eye contact, and listeners nod back.
Anything the author set (`look`, gestures) is left as written.
"""
from __future__ import annotations

GAZE = 32.0          # full turn towards someone, same scale as `look`
GAZE_BLEND = 0.4     # seconds a head takes to turn


def _turns(people):
    """[(start, end, index)] for every spoken interval, in order."""
    return sorted((float(a), float(b), i) for i, o in enumerate(people)
                  for a, b in o.get("speaking", []) if b > a)


def _towards(source, target):
    return GAZE if float(target.get("x", 0)) > float(source.get("x", 0)) else -GAZE


def _authored_gaze(obj):
    return "look" in obj or any("look" in a for a in obj.get("actions", []))


def direct(objects):
    """Return the scene objects with conversation actions added to the people."""
    people = [o for o in objects if o.get("type") == "person"]
    turns = _turns(people)
    if not turns:
        return objects
    extra = [[] for _ in people]
    gaze = [{} for _ in people]  # per person: {time: look}
    for number, (start, end, who) in enumerate(turns):
        speaker = people[who]
        others = [i for i in range(len(people)) if i != who]
        if others:
            # Talk to the person being answered, else whoever speaks next, else the nearest.
            near = [t[2] for t in reversed(turns[:number]) if t[2] != who]
            near += [t[2] for t in turns[number + 1:] if t[2] != who]
            partner = near[0] if near else min(
                others, key=lambda i: abs(people[i].get("x", 0) - speaker.get("x", 0)))
            gaze[who][start] = _towards(speaker, people[partner])
            for i in others:
                gaze[i][start] = _towards(people[i], speaker)
        length = end - start
        # The head marks the stresses of the sentence.
        at = start + 0.35
        beat = 0
        while at < end - 0.4:
            extra[who].append({"at": round(at, 3), "head_nod": 0.05 if beat % 2 == 0 else 0.028,
                               "duration": 0.42})
            at += 1.15 if beat % 2 == 0 else 0.85
            beat += 1
        # A listener nods to show they are following.
        if others and length > 1.6:
            listener = others[number % len(others)]
            extra[listener].append({"at": round(start + length * 0.62, 3), "head_nod": 0.06,
                                    "duration": 0.55})
        # Hands rest for a moment in a long line instead of holding one gesture.
        explaining = [a for a in speaker.get("actions", [])
                      if "arm_pose" in a and abs(float(a.get("at", 0)) - start) < 0.01]
        if length > 3.4 and explaining and explaining[-1]["arm_pose"] == "explain":
            extra[who].append({"at": round(start + length * 0.45, 3), "arm_pose": "swing", "blend": 0.5})
            extra[who].append({"at": round(start + length * 0.68, 3), "arm_pose": "explain", "blend": 0.45})
    result = []
    index = 0
    for obj in objects:
        if obj.get("type") != "person":
            result.append(obj)
            continue
        added = list(extra[index])
        if not _authored_gaze(obj):
            added += [{"at": at, "look": look, "blend": GAZE_BLEND} for at, look in gaze[index].items()]
        result.append({**obj, "actions": list(obj.get("actions", [])) + added} if added else obj)
        index += 1
    return result
