from pathlib import Path

from PIL import Image, ImageDraw

from limb_geometry import character_limb_segments, limb_collision_warnings
from visual_regression import ACTIONS, build_contact_sheet
from characters import PRESETS, _Pen, _draw_hand, _front_head_outline


def _person(character_id, x, **extra):
    return {"type": "person", "character_id": character_id, "preset": "boy",
            "x": x, "y": 300, "size": 180, **extra}


def test_character_limb_geometry_tracks_both_arms_and_legs():
    segments = character_limb_segments(_person("a", 100), 0.5)
    assert len(segments) == 8
    assert {item["name"] for item in segments} == {
        "left_leg_upper", "left_leg_lower", "right_leg_upper", "right_leg_lower",
        "left_arm_upper", "left_arm_lower", "right_arm_upper", "right_arm_lower",
    }
    assert all(item["radius"] > 0 for item in segments)


def test_limb_collision_hints_detect_close_characters_and_ignore_distant_ones():
    close = [_person("a", 200), _person("b", 220)]
    distant = [_person("a", 100), _person("b", 900)]
    assert limb_collision_warnings(close, 0.4)
    assert limb_collision_warnings(distant, 0.4) == []


def test_limb_geometry_supports_side_view_and_action_timeline():
    obj = _person("a", 100, view="side", actions=[
        {"at": 0.2, "view": "side", "walk": True, "gait": "run"},
        {"at": 0.5, "arm_pose": "wave"},
    ])
    segments = character_limb_segments(obj, 0.7)
    assert len(segments) == 8
    assert any("arm" in item["name"] for item in segments)


def test_contact_sheet_contains_all_presets_and_action_variants(tmp_path):
    output = build_contact_sheet(tmp_path / "ng2-contact-sheet.png")
    with Image.open(output) as sheet:
        assert sheet.format == "PNG"
        assert sheet.size == ((len(ACTIONS) + 1) * 240, (len(PRESETS) + 1) * 260)
        assert sheet.getbbox() is not None



def test_articulated_hand_has_separated_fingers_and_pointing_pose():
    def hand_image(pose="idle", side_view=False):
        image = Image.new("RGBA", (260, 260), (0, 0, 0, 0))
        pen = _Pen(ImageDraw.Draw(image), 130, 70, 220)
        _draw_hand(pen, (0.0, 0.0), (0.0, -0.1), "#D99B78", "#29232A",
                   pose=pose, side_view=side_view)
        return image

    idle = hand_image()
    pointing = hand_image("point")
    profile = hand_image(side_view=True)
    assert idle.getbbox() is not None
    assert pointing.getbbox() is not None
    assert idle.tobytes() != pointing.tobytes()
    assert idle.tobytes() != profile.tobytes()



def test_front_head_outline_has_symmetric_cheeks_and_tapered_jaw():
    outline = _front_head_outline()
    assert len(outline) >= 16
    assert outline[0] == (0.0, -1.0)
    assert outline[9] == (0.0, 1.06)
    assert all((x, y) in outline for x, y in [(-px, py) for px, py in outline])
    cheek_width = max(abs(x) for x, y in outline if 0.15 <= y <= 0.35)
    jaw_width = max(abs(x) for x, y in outline if y >= 0.9)
    assert cheek_width > jaw_width * 1.7
