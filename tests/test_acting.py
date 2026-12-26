import pytest
from PIL import Image

import characters
import render


def person(t=1.0, **extra):
    layer = Image.new("RGBA", (400, 500), (0, 0, 0, 0))
    render.draw_person(layer, {"type": "person", "x": 200, "y": 480, "size": 300, **extra}, t)
    return layer


def solid_box(layer):
    return layer.getchannel("A").point(lambda a: 255 if a > 200 else 0).getbbox()


def test_sitting_lowers_the_head():
    assert solid_box(person(sit=True, seat=False))[1] > solid_box(person())[1] + 30


def test_jump_leaves_the_ground_and_lands():
    actions = [{"at": 1, "jump": 0.25, "duration": 0.6}]
    assert solid_box(person(1.3, actions=actions))[3] < solid_box(person())[3] - 40
    assert characters.acting_at({"actions": actions}, 1.7)["jump"] == 0


@pytest.mark.parametrize("preset", characters.PRESETS)
def test_side_view_differs_and_mirrors(preset):
    right = person(preset=preset, view="side")
    left = person(preset=preset, view="side", facing=-1)
    assert right.tobytes() != person(preset=preset).tobytes()
    assert right.tobytes() != left.tobytes()


@pytest.mark.parametrize("item", characters.HOLDABLE)
@pytest.mark.parametrize("view", characters.VIEWS)
def test_held_items_are_visible(item, view):
    assert person(hold=item, view=view).tobytes() != person(view=view).tobytes()


def test_turn_narrows_at_the_switch():
    obj = {"actions": [{"at": 1, "view": "side"}]}
    assert characters.acting_at(obj, 1.0)["turn"] < 0.3
    assert characters.acting_at(obj, 2.0)["turn"] == 1.0


def test_closeup_zooms_on_target_and_stays_inside_the_frame():
    scene = {"duration": 4, "shots": [{"at": 1, "shot": "closeup", "target": "b"}],
             "objects": [{"type": "person", "name": "a", "x": 100, "y": 650, "size": 380},
                         {"type": "person", "name": "b", "x": 1250, "y": 650, "size": 380}]}
    assert render.shot_view(scene, (1280, 720), 0.5) is None
    left, top, zoom = render.shot_view(scene, (1280, 720), 2)
    assert zoom > 2 and left + 1280 / zoom == pytest.approx(1280) and 0 <= top <= 720 - 720 / zoom


@pytest.mark.parametrize("bad", [{"view": "back"}, {"gait": "fly"}, {"hold": "car"}, {"actions": [{"at": 0, "jump": 3}]}])
def test_bad_acting_values_are_rejected(bad):
    with pytest.raises(ValueError):
        render.validate({"scenes": [{"duration": 1, "objects": [{"type": "person", **bad}]}]})


def test_unknown_shot_target_is_rejected():
    with pytest.raises(ValueError, match="not a named person"):
        render.validate({"scenes": [{"duration": 1, "objects": [], "shots": [{"shot": "closeup", "target": "x"}]}]})



def test_gaze_action_blends_smoothly_between_targets():
    obj = {"look": -20, "actions": [{"at": 1.0, "look": 20, "blend": 1.0}]}
    before = characters.acting_at(obj, 0.9)["look"]
    halfway = characters.acting_at(obj, 1.5)["look"]
    settled = characters.acting_at(obj, 2.0)["look"]
    assert before == -20
    assert halfway == pytest.approx(0)
    assert settled == 20


def test_gaze_action_can_snap_when_blend_is_zero():
    obj = {"look": -10, "actions": [{"at": 1.0, "look": 15, "blend": 0}]}
    assert characters.acting_at(obj, 0.99)["look"] == -10
    assert characters.acting_at(obj, 1.0)["look"] == 15


def test_gaze_out_of_range_is_rejected():
    with pytest.raises(ValueError, match="look must be between"):
        render.validate({"scenes": [{"duration": 1, "objects": [
            {"type": "person", "look": 50}
        ]}]})



def test_blink_action_closes_and_reopens_eyes_smoothly():
    obj = {"actions": [{"at": 1.0, "blink": True, "duration": 0.2}]}
    assert characters.acting_at(obj, 0.99)["blink"] == 0
    assert characters.acting_at(obj, 1.1)["blink"] == pytest.approx(1.0)
    assert characters.acting_at(obj, 1.2)["blink"] == pytest.approx(0.0, abs=1e-8)


def test_head_nod_is_a_timed_smooth_pulse():
    obj = {"actions": [{"at": 1.0, "head_nod": 0.12, "duration": 0.6}]}
    assert characters.acting_at(obj, 0.9)["head_nod"] == 0
    assert characters.acting_at(obj, 1.3)["head_nod"] == pytest.approx(0.12)
    assert characters.acting_at(obj, 1.6)["head_nod"] == pytest.approx(0.0, abs=1e-8)


@pytest.mark.parametrize("bad", [{"head_nod": 0.3}, {"head_nod": float("nan")}, {"blink": True, "duration": 0}])
def test_invalid_head_and_blink_actions_are_rejected(bad):
    with pytest.raises(ValueError):
        render.validate({"scenes": [{"duration": 2, "objects": [
            {"type": "person", "actions": [{"at": 0, **bad}]}
        ]}]})
