import pytest

import story


def _build(lines):
    return story.build(
        "রহিম = boy\nকরিম = man\nসালমা = woman\n@ village\n" + lines
    )["scenes"][0]


def test_explicit_background_react_stages_silent_cast_and_applies_reaction():
    scene = _build(
        "রহিম (background_react): সবাই হাততালি দিল!\n"
        "করিম: দারুণ!\n"
    )
    actors = {obj["name"]: obj for obj in scene["objects"] if obj.get("type") == "person"}
    silent = actors["সালমা"]
    assert silent["role"] == "background"
    assert silent["speaker_id"] is None
    assert silent["speaking"] == []
    assert silent["size"] < actors["রহিম"]["size"]
    assert scene["background_reactions"][0]["type"] == "background_applause"
    assert any(action.get("arm_pose") == "clap" for action in silent["actions"])


def test_background_cast_is_not_added_without_explicit_modifier():
    scene = _build("রহিম: কেমন আছো?\nকরিম: ভালো আছি।\n")
    names = [obj["name"] for obj in scene["objects"] if obj.get("type") == "person"]
    assert names == ["রহিম", "করিম"]
    assert scene["background_reactions"] == []


def test_background_react_requires_a_silent_cast_member():
    with pytest.raises(story.ScriptError, match="requires at least one silent cast member"):
        story.build(
            "রহিম = boy\n@ village\n"
            "রহিম (background_react): সবাই হাততালি দিল!\n"
        )


def test_unknown_reaction_phrase_defaults_to_attentive_listening():
    scene = _build(
        "রহিম (background_react): আজ আমরা নদীর ধারে যাব!\n"
        "করিম: চলো!\n"
    )
    event = scene["background_reactions"][0]
    assert event["type"] == "background_attention"
