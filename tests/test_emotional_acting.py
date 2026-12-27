import pytest

from emotional_acting import EMOTIONAL_PROFILES, plan_emotional_performance


@pytest.mark.parametrize("emotion", sorted(EMOTIONAL_PROFILES))
def test_emotional_performance_synchronizes_face_body_and_gesture(emotion):
    plan = plan_emotional_performance("রহিম", emotion, 1.0, 1.5)
    onset, accent, release = plan["actions"]
    profile = EMOTIONAL_PROFILES[emotion]
    assert plan["character"] == "রহিম"
    assert plan["emotion"] == emotion
    assert onset["at"] == 1.0
    assert onset["expression"] == profile["expression"]
    assert onset["arm_pose"] == profile["arm_pose"]
    assert onset["body_lean"] == profile["body_lean"]
    assert {"eye_open", "brow_raise", "squint"} <= onset.keys()
    assert accent["at"] > onset["at"]
    assert accent["blink"] is True
    assert "head_nod" in accent
    assert release["at"] == plan["end"]
    assert release["expression"] == "neutral"
    assert release["body_lean"] == 0.0


@pytest.mark.parametrize("at,duration", [(-1, 1), (0, 0.1), (0, 11), (float("nan"), 1), (0, float("inf"))])
def test_invalid_emotional_performance_timing_is_rejected(at, duration):
    with pytest.raises(ValueError):
        plan_emotional_performance("রহিম", "happy", at, duration)


def test_invalid_character_and_emotion_are_rejected():
    with pytest.raises(ValueError, match="character"):
        plan_emotional_performance("", "happy", 0)
    with pytest.raises(ValueError, match="unsupported emotion"):
        plan_emotional_performance("রহিম", "fear", 0)
