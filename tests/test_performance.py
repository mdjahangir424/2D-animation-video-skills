import pytest

import cast
from characters import acting_at
from performance import PROFILES, expand_primitive, resolve_profile


def test_every_character_preset_has_a_complete_performance_profile():
    expected = {"blink_period", "blink_offset", "walk_speed", "run_speed", "idle_breath"}
    assert set(PROFILES) == {"boy", "girl", "man", "woman", "elder", "teacher",
                             "farmer", "fisherman", "bou", "dadi", "rakhal", "kishori", *cast.BASES}
    assert all(set(profile) == expected for profile in PROFILES.values())


def test_profile_is_fresh_and_explicit_values_override_defaults():
    first = resolve_profile("elder")
    second = resolve_profile("elder", {"walk_speed": 9.0})
    assert first["walk_speed"] == PROFILES["elder"]["walk_speed"]
    assert second["walk_speed"] == 9.0
    second["blink_period"] = 1
    assert first["blink_period"] != 1


@pytest.mark.parametrize("overrides", [
    {"unknown": 1}, {"walk_speed": 0}, {"blink_period": -1},
    {"idle_breath": 0.1}, {"walk_speed": True},
])
def test_invalid_profile_overrides_are_rejected(overrides):
    with pytest.raises((TypeError, ValueError)):
        resolve_profile("boy", overrides)


@pytest.mark.parametrize("name", [
    "greeting", "celebrate", "reassure", "thinking", "surprise",
    "walk_start", "walk_stop", "run_start", "run_stop", "turn_left", "turn_right",
    "wave", "point", "clap", "happy_reaction", "sad_reaction", "hold_book", "release_item",
])
def test_action_primitives_expand_to_supported_timeline_actions(name):
    actions = expand_primitive(name, 2.0)
    assert len(actions) == 2
    assert actions[0]["at"] == 2.0
    assert actions[1]["at"] > 2.0


def test_unknown_action_primitive_is_rejected():
    with pytest.raises(ValueError, match="unknown action primitive"):
        expand_primitive("teleport", 0)


def test_walk_and_run_primitives_change_the_live_character_state():
    obj = {"walk": False, "gait": "walk", "actions": [{"at": 1.0, "walk": True, "gait": "run"}]}
    assert acting_at(obj, 0.5)["walk"] is False
    state = acting_at(obj, 1.1)
    assert state["walk"] is True
    assert state["gait"] == "run"


def test_walk_stop_primitive_can_return_character_to_idle():
    obj = {"walk": True, "actions": [{"at": 2.0, "walk": False}]}
    assert acting_at(obj, 1.0)["walk"] is True
    assert acting_at(obj, 2.1)["walk"] is False
