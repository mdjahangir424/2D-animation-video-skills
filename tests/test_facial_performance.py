import pytest
from PIL import Image

import characters
import facial_performance
import render


def test_expression_profile_supplies_coherent_facial_channels():
    state = facial_performance.resolve_facial_state({"expression": "surprised"}, 0)
    assert state == {"eye_open": 1.35, "brow_raise": 0.42, "squint": 0.0}


def test_facial_channels_blend_smoothly_between_expression_beats():
    obj = {"expression": "neutral", "actions": [
        {"at": 1.0, "expression": "surprised", "blend": 1.0}
    ]}
    before = facial_performance.resolve_facial_state(obj, 0.9)
    halfway = facial_performance.resolve_facial_state(obj, 1.5)
    settled = facial_performance.resolve_facial_state(obj, 2.0)
    assert before["eye_open"] == pytest.approx(1.0)
    assert halfway["eye_open"] == pytest.approx(1.175)
    assert settled["eye_open"] == pytest.approx(1.35)
    assert halfway["brow_raise"] == pytest.approx(0.21)


def test_explicit_facial_channels_override_expression_profile():
    obj = {"expression": "angry", "actions": [
        {"at": 0.5, "eye_open": 1.2, "brow_raise": 0.3, "squint": 0.0, "blend": 0}
    ]}
    state = facial_performance.resolve_facial_state(obj, 0.5)
    assert state["eye_open"] == pytest.approx(1.2)
    assert state["brow_raise"] == pytest.approx(0.3)
    assert state["squint"] == pytest.approx(0.0)


@pytest.mark.parametrize("bad", [
    {"eye_open": 0}, {"eye_open": 1.7}, {"eye_open": float("nan")},
    {"brow_raise": 0.6}, {"brow_raise": float("inf")},
    {"squint": -0.1}, {"squint": 1.1},
])
def test_invalid_facial_channels_are_rejected(bad):
    with pytest.raises(ValueError):
        render.validate({"scenes": [{"duration": 2, "objects": [
            {"type": "person", **bad}
        ]}]})


def test_invalid_facial_action_is_rejected():
    with pytest.raises(ValueError, match="squint"):
        render.validate({"scenes": [{"duration": 2, "objects": [
            {"type": "person", "actions": [{"at": 0.5, "squint": 1.5}]}
        ]}]})


def test_facial_controls_change_rendered_character_pixels():
    def draw(extra):
        layer = Image.new("RGBA", (400, 500), (0, 0, 0, 0))
        render.draw_person(layer, {
            "type": "person", "x": 200, "y": 480, "size": 300,
            "expression": "neutral", **extra
        }, 1.0)
        return layer.tobytes()

    assert draw({"eye_open": 0.35}) != draw({"eye_open": 1.0})
    assert draw({"brow_raise": 0.45}) != draw({"brow_raise": 0.0})
    assert draw({"squint": 0.9}) != draw({"squint": 0.0})
