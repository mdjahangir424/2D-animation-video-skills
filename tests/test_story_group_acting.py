import pytest

import story


def _build(lines):
    return story.build(
        "রহিম = boy\nকরিম = man\nসালমা = woman\n@ village\n" + lines
    )["scenes"][0]


def test_explicit_group_applause_coordinates_all_scene_characters():
    scene = _build(
        "রহিম (group_applause): আমরা জিতেছি!\n"
        "করিম: দারুণ খবর!\n"
        "সালমা: অভিনন্দন!\n"
    )
    event = scene["group_actions"][0]
    actors = {obj["name"]: obj for obj in scene["objects"] if obj.get("type") == "person"}
    assert event["type"] == "group_applause"
    assert event["participants"] == ["রহিম", "করিম", "সালমা"]
    assert all(
        any(action.get("arm_pose") == "clap" for action in actors[name]["actions"])
        for name in event["participants"]
    )


def test_bengali_group_phrase_is_inferred():
    scene = _build(
        "রহিম: সবাই হাততালি দিল!\n"
        "করিম: খুব ভালো!\n"
    )
    assert scene["group_actions"][0]["type"] == "group_applause"


def test_group_action_requires_two_speaking_characters():
    with pytest.raises(story.ScriptError, match="requires at least two characters"):
        story.build(
            "রহিম = boy\n@ village\n"
            "রহিম (group_cheer): সবাই উল্লাস করল!\n"
        )


def test_ordinary_dialogue_has_empty_group_action_list():
    scene = _build("রহিম: কেমন আছো?\nকরিম: ভালো আছি।\n")
    assert scene["group_actions"] == []
