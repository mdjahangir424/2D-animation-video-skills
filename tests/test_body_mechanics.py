import pytest
from PIL import Image

import body_mechanics
import characters
import render
from limb_geometry import character_limb_segments


def test_walk_and_run_supply_different_counterbalance_and_lean():
    walk = body_mechanics.resolve_body_mechanics(
        {"walk": True}, 0.2, walking=True, gait=0.8
    )
    run = body_mechanics.resolve_body_mechanics(
        {"walk": True, "gait": "run"}, 0.2, walking=True, running=True, gait=0.8
    )
    assert walk["lean"] < run["lean"]
    assert walk["counterbalance"] < 0
    assert run["counterbalance"] < walk["counterbalance"]


def test_body_channels_blend_smoothly_across_actions():
    obj = {"body_lean": 0.0, "actions": [
        {"at": 1.0, "body_lean": 0.12, "body_balance": -0.4,
         "stride_scale": 1.3, "blend": 1.0}
    ]}
    before = body_mechanics.resolve_body_mechanics(obj, 0.9)
    halfway = body_mechanics.resolve_body_mechanics(obj, 1.5)
    settled = body_mechanics.resolve_body_mechanics(obj, 2.0)
    assert before["lean"] == pytest.approx(0.0)
    assert halfway["lean"] == pytest.approx(0.06)
    assert settled["lean"] == pytest.approx(0.12)
    assert halfway["counterbalance"] == pytest.approx(-0.2)
    assert halfway["stride_scale"] == pytest.approx(1.15)


@pytest.mark.parametrize("bad", [
    {"body_lean": 0.21}, {"body_lean": float("nan")},
    {"body_balance": -1.1}, {"stride_scale": 1.6},
    {"stride_scale": 0.4},
])
def test_invalid_body_mechanics_values_are_rejected(bad):
    with pytest.raises(ValueError):
        render.validate({"scenes": [{"duration": 2, "objects": [
            {"type": "person", **bad}
        ]}]})


def test_invalid_body_action_is_rejected():
    with pytest.raises(ValueError, match="body_lean"):
        render.validate({"scenes": [{"duration": 2, "objects": [
            {"type": "person", "actions": [{"at": 0.5, "body_lean": 0.3}]}
        ]}]})


def test_stride_scale_changes_front_view_articulated_geometry():
    obj = {"type": "person", "x": 200, "y": 480, "size": 300,
           "walk": True, "walk_speed": 8.0}
    normal = character_limb_segments(obj, 0.35)
    scaled = character_limb_segments({**obj, "stride_scale": 1.4}, 0.35)
    normal_foot = next(s for s in normal if s["name"] == "left_leg_lower")["b"]
    scaled_foot = next(s for s in scaled if s["name"] == "left_leg_lower")["b"]
    assert normal_foot != scaled_foot


def test_side_view_body_lean_changes_rendered_character():
    def draw(lean):
        layer = Image.new("RGBA", (400, 500), (0, 0, 0, 0))
        render.draw_person(layer, {
            "type": "person", "x": 200, "y": 480, "size": 300,
            "view": "side", "body_lean": lean
        }, 1.0)
        return layer.tobytes()
    assert draw(0.0) != draw(0.15)


def test_motion_continuity_sampler_returns_ordered_samples_and_flags_sharp_changes():
    report = body_mechanics.sample_motion_continuity(
        {"body_lean": 0.0, "actions": [
            {"at": 0.5, "body_lean": 0.15, "blend": 0.05}
        ]},
        [0.0, 0.5, 0.6, 1.0],
    )
    assert [sample["time"] for sample in report["samples"]] == [0.0, 0.5, 0.6, 1.0]
    assert report["warnings"]



def test_secondary_motion_is_stable_per_character_and_varies_over_time():
    actor = {"character_id": "rahim", "walk": False}
    first = body_mechanics.resolve_body_mechanics(actor, 0.4)
    repeated = body_mechanics.resolve_body_mechanics(actor, 0.4)
    later = body_mechanics.resolve_body_mechanics(actor, 1.1)
    assert first["torso_sway"] == pytest.approx(repeated["torso_sway"])
    assert first["head_lag"] == pytest.approx(repeated["head_lag"])
    assert first["breath"] == pytest.approx(repeated["breath"])
    assert (first["torso_sway"], first["head_lag"], first["breath"]) != (
        later["torso_sway"], later["head_lag"], later["breath"]
    )


def test_secondary_motion_uses_distinct_stable_phases_for_different_characters():
    left = body_mechanics.resolve_body_mechanics({"character_id": "rahim"}, 0.8)
    right = body_mechanics.resolve_body_mechanics({"character_id": "karim"}, 0.8)
    assert (left["torso_sway"], left["breath"]) != (right["torso_sway"], right["breath"])


def test_secondary_motion_stays_subtle_and_bounded_during_gait():
    state = body_mechanics.resolve_body_mechanics(
        {"character_id": "runner"}, 0.8, walking=True, running=True, gait=0.95
    )
    assert abs(state["torso_sway"]) <= 0.025
    assert abs(state["head_lag"]) <= 0.012
    assert abs(state["breath"]) <= 0.0022
