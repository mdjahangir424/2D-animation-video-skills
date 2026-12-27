import math

import pytest

from crowd_intelligence import PROFILES, plan_crowd_behavior


def _plan(names=("a", "b", "c"), seed=7):
    return plan_crowd_behavior(
        names, "lead", 2.0, 1.5,
        {"lead": 500, **{name: i * 180 for i, name in enumerate(names)}},
        seed=seed,
    )


def test_crowd_profiles_are_deterministic_for_same_seed_and_ids():
    assert _plan() == _plan()


def test_crowd_profiles_vary_across_character_ids():
    event = _plan(tuple(f"character_{i}" for i in range(12)))
    profiles = {item["profile"] for item in event["behaviors"].values()}
    assert len(profiles) > 1
    assert profiles <= set(PROFILES)


def test_each_character_gets_renderer_supported_individual_cues():
    event = _plan()
    for behavior in event["behaviors"].values():
        assert behavior["actions"]
        for action in behavior["actions"]:
            assert action["at"] >= event["start"]
            assert action["at"] < event["end"]
            assert set(action) <= {"at", "head_nod", "duration", "blink", "look", "blend"}


def test_curious_glance_returns_toward_focal_character():
    names = [f"cast_{i}" for i in range(40)]
    event = _plan(names)
    for name, behavior in event["behaviors"].items():
        if behavior["profile"] == "curious_glance":
            looks = [action["look"] for action in behavior["actions"] if "look" in action]
            assert len(looks) == 2
            assert abs(looks[1]) == 32
            break
    else:
        pytest.fail("seeded test cast should include a curious_glance profile")


@pytest.mark.parametrize("args", [
    ([], "lead", 0, 1, {"lead": 0}),
    (["a", "a"], "lead", 0, 1, {"a": 0, "lead": 1}),
    (["lead"], "lead", 0, 1, {"lead": 0}),
    (["a"], "", 0, 1, {"a": 0}),
    (["a"], "lead", -1, 1, {"a": 0, "lead": 1}),
    (["a"], "lead", 0, 0.2, {"a": 0, "lead": 1}),
    (["a"], "lead", 0, 1, {"a": math.inf, "lead": 1}),
])
def test_invalid_crowd_plans_are_rejected(args):
    with pytest.raises(ValueError):
        plan_crowd_behavior(*args)


def test_missing_position_is_rejected():
    with pytest.raises(ValueError, match="position"):
        plan_crowd_behavior(["a"], "lead", 0, positions={"a": 0})
