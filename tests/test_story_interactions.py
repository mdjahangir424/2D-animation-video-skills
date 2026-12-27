import pytest

import story


def _build(lines):
    return story.build(
        "রহিম = boy\nকরিম = man\n@ village\n" + lines
    )["scenes"][0]


def test_bengali_handshake_creates_reciprocal_interaction_and_actor_actions():
    scene = _build("রহিম: করিমের সঙ্গে হাত মেলাল।\nকরিম: ভালো লাগল।\n")
    event = scene["interactions"][0]
    actors = {obj["name"]: obj for obj in scene["objects"] if obj.get("type") == "person"}
    assert event["type"] == "handshake"
    assert event["participants"] == ["রহিম", "করিম"]
    assert any(a.get("arm_pose") == "explain" for a in actors["রহিম"]["actions"])
    assert any(a.get("arm_pose") == "explain" for a in actors["করিম"]["actions"])


def test_explicit_greeting_direction_is_supported():
    scene = _build("রহিম (greeting): আসসালামু আলাইকুম।\nকরিম: ওয়ালাইকুম সালাম।\n")
    assert scene["interactions"][0]["type"] == "greeting"
    assert scene["interactions"][0]["contact"] is False


def test_interaction_requires_a_second_character():
    with pytest.raises(story.ScriptError, match="requires another character"):
        story.build("রহিম = boy\n@ village\nরহিম: করমর্দন করল।\n")


def test_ordinary_dialogue_keeps_existing_schema_without_interaction():
    scene = _build("রহিম: কেমন আছো?\nকরিম: ভালো আছি।\n")
    assert scene["interactions"] == []
    assert scene["shots"][0]["shot"] == "medium"
