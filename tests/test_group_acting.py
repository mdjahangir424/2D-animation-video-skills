import math

import pytest

from group_acting import infer_group_action, plan_group_action


@pytest.mark.parametrize("text,kind", [
    ("সবাই হাততালি দিল", "group_applause"),
    ("সবাই উল্লাস করল", "group_cheer"),
    ("সবাই অবাক হলো", "group_surprise"),
    ("সবাই তার দিকে তাকাল", "group_attention"),
    ("Everyone applauded", "group_applause"),
    ("The group cheered", "group_cheer"),
])
def test_explicit_collective_phrase_inference(text, kind):
    assert infer_group_action(text) == kind


def test_ambiguous_sentence_does_not_infer_group_action():
    assert infer_group_action("রহিম বাড়ি গেল") is None


def test_group_plan_coordinates_all_characters_with_stagger_and_focus():
    event = plan_group_action(
        "group_applause", ["রহিম", "করিম", "সালমা"], "রহিম", 2.0, 1.0,
        {"রহিম": 200, "করিম": 600, "সালমা": 900},
    )
    assert event["participants"] == ["রহিম", "করিম", "সালমা"]
    assert event["actions"]["রহিম"]["arm_pose"] == "clap"
    assert event["actions"]["করিম"]["expression"] == "happy"
    assert event["actions"]["করিম"]["look"] == -32
    assert event["actions"]["সালমা"]["at"] > event["actions"]["করিম"]["at"]
    assert event["end"] == 3.0


@pytest.mark.parametrize("args", [
    ("unknown", ["a", "b"], "a", 0),
    ("group_cheer", ["a"], "a", 0),
    ("group_cheer", ["a", "a"], "a", 0),
    ("group_cheer", ["a", "b"], "c", 0),
    ("group_cheer", ["a", "b"], "a", -1),
    ("group_cheer", ["a", "b"], "a", 0, 0),
    ("group_cheer", ["a", "b"], "a", math.nan),
])
def test_invalid_group_plan_is_rejected(args):
    with pytest.raises(ValueError):
        plan_group_action(*args)
