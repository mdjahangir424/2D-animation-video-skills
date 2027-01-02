"""People who talk look at each other and move like speakers and listeners."""
import pytest

import characters
import conversation
import speech_shapes


def _scene():
    return [
        {"type": "person", "name": "a", "x": 300, "speaking": [[0.5, 5.0]], "facing": 1},
        {"type": "person", "name": "b", "x": 900, "speaking": [[5.5, 7.0]], "facing": -1},
    ]


def test_people_turn_to_each_other():
    a, b = conversation.direct(_scene())
    assert characters.acting_at(a, 1.5)["look"] > 20
    assert characters.acting_at(b, 1.5)["look"] < -20


def test_authored_look_is_kept():
    scene = _scene()
    scene[0]["look"] = 0
    a, _ = conversation.direct(scene)
    assert not any("look" in action for action in a["actions"])


def test_speaker_nods_and_listener_acknowledges():
    a, b = conversation.direct(_scene())
    assert sum("head_nod" in action for action in a["actions"]) >= 2
    assert any("head_nod" in action and action["at"] < 5.0 for action in b["actions"])


@pytest.mark.parametrize("facing", [1, -1])
def test_gaze_keeps_its_screen_direction_when_mirrored(facing, monkeypatch):
    seen = []
    monkeypatch.setattr(characters, "_draw", lambda pen, o, t, act: seen.append(o["look"]))
    from PIL import Image
    obj = {"type": "person", "preset": "boy", "x": 100, "y": 200, "size": 150, "facing": facing, "look": 32}
    characters.draw_person(Image.new("RGBA", (200, 220)), obj, 0.0)
    assert seen == [32 * facing]  # the canvas is flipped afterwards for facing -1


def test_quiet_voice_rests_the_lips():
    lines = [[0.0, 1.0, "আমার মা"]]
    assert speech_shapes.natural_viseme(0.5, lines, loudness=0.0)["viseme"] == "REST"
    assert speech_shapes.natural_viseme(2.0, lines) is None
