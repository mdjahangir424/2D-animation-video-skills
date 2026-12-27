import math

import pytest

from reaction_intelligence import REACTION_PROFILES, plan_character_reaction


def _plan(emotion="sad"):
    return plan_character_reaction("listener", "speaker", emotion, 2.0, 1.5,
                                   listener_x=200, speaker_x=500)


@pytest.mark.parametrize("emotion", REACTION_PROFILES)
def test_supported_emotions_produce_distinct_renderer_cues(emotion):
    event = _plan(emotion)
    assert event["type"] == "character_emotional_reaction"
    assert event["emotion"] == emotion
    assert event["profile"] == REACTION_PROFILES[emotion]["name"]
    actions = event["actions"]["listener"]
    assert len(actions) == 2
    assert actions[0]["expression"] == REACTION_PROFILES[emotion]["expression"]
    assert actions[0]["arm_pose"] == REACTION_PROFILES[emotion]["arm_pose"]
    assert actions[0]["look"] == 28
    assert actions[1]["expression"] == "neutral"
    assert actions[1]["at"] == event["end"]


def test_reaction_is_deterministic_and_faces_left_when_speaker_is_left():
    assert _plan() == _plan()
    event = plan_character_reaction("listener", "speaker", "happy", 0, 1,
                                     listener_x=500, speaker_x=200)
    assert event["actions"]["listener"][0]["look"] == -28


@pytest.mark.parametrize("args", [
    ("", "speaker", "sad", 0, 1, 0, 1),
    ("speaker", "speaker", "sad", 0, 1, 0, 1),
    ("listener", "", "sad", 0, 1, 0, 1),
    ("listener", "speaker", "unknown", 0, 1, 0, 1),
    ("listener", "speaker", "sad", -1, 1, 0, 1),
    ("listener", "speaker", "sad", 0, 0.1, 0, 1),
    ("listener", "speaker", "sad", 0, 1, math.inf, 1),
])
def test_invalid_reaction_inputs_are_rejected(args):
    with pytest.raises(ValueError):
        plan_character_reaction(*args)
