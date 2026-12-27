import math

import pytest

from background_acting import infer_background_reaction, plan_background_reaction


@pytest.mark.parametrize("text,kind", [
    ("সবাই হাততালি দিল", "applause"),
    ("পেছনের লোকেরা অবাক হয়ে গেল", "surprise"),
    ("দর্শকেরা উল্লাস করল", "cheer"),
    ("তারা চিন্তিত হয়ে তাকাল", "concern"),
    ("Everyone listened carefully", "attention"),
])
def test_explicit_reaction_phrase_inference(text, kind):
    assert infer_background_reaction(text) == kind


def test_ambiguous_text_does_not_infer_background_reaction():
    assert infer_background_reaction("রহিম বাড়ি গেল") is None


def test_background_plan_staggers_and_faces_focal_character():
    event = plan_background_reaction(
        "applause", ["করিম", "সালমা"], "রহিম", 2.0, 1.0,
        {"রহিম": 500, "করিম": 200, "সালমা": 900},
    )
    assert event["type"] == "background_applause"
    assert event["actions"]["করিম"]["arm_pose"] == "clap"
    assert event["actions"]["সালমা"]["expression"] == "happy"
    assert event["actions"]["করিম"]["look"] == 32
    assert event["actions"]["সালমা"]["look"] == -32
    assert event["actions"]["সালমা"]["at"] > event["actions"]["করিম"]["at"]


@pytest.mark.parametrize("args", [
    ("unknown", ["a"], "f", 0),
    ("cheer", [], "f", 0),
    ("cheer", ["a", "a"], "f", 0),
    ("cheer", ["f"], "f", 0),
    ("cheer", ["a"], "f", -1),
    ("cheer", ["a"], "f", math.nan),
    ("cheer", ["a"], "f", 0, 0),
    ("cheer", ["a"], "f", 0, 1, {"a": 1}),
])
def test_invalid_background_plan_is_rejected(args):
    with pytest.raises(ValueError):
        plan_background_reaction(*args)


def test_background_plan_requires_finite_positions():
    with pytest.raises(ValueError, match="finite"):
        plan_background_reaction("cheer", ["a"], "f", 0, positions={"a": 1, "f": math.inf})
