from pathlib import Path

from PIL import Image, ImageDraw

from limb_geometry import character_limb_segments, limb_collision_warnings
from visual_regression import ACTIONS, build_contact_sheet
from characters import PRESETS, _Pen, _draw_hand, _draw_shoe, _front_head_outline, _front_torso_outline, draw_person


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


def test_tapered_anatomical_limb_renders_joint_and_narrowing():
    image = Image.new("RGBA", (280, 280), (0, 0, 0, 0))
    pen = _Pen(ImageDraw.Draw(image), 140, 140, 220)
    pen.tapered_limb(
        [(-0.16, -0.38), (0.0, -0.18), (0.08, 0.02)],
        "#D99B78", "#29232A", (0.10, 0.068, 0.038), joint_radius=0.04,
    )
    alpha = image.getchannel("A")
    assert alpha.getbbox() is not None
    assert sum(1 for value in alpha.getdata() if value) > 250


def test_long_hairstyle_keeps_face_skin_visible():
    image = Image.new("RGBA", (240, 260), "#FFFFFF")
    draw_person(image, {
        "type": "person", "preset": "woman", "x": 120, "y": 242, "size": 170,
        "expression": "neutral",
    }, 0.0)
    # Long hair may frame the face, but a visible central cheek area must remain
    # skin rather than being covered by the back-hair silhouette.
    face_region = image.crop((108, 101, 132, 125)).convert("RGB")
    skin_pixels = sum(1 for pixel in face_region.getdata() if pixel == (241, 194, 155))
    assert skin_pixels > 20

def test_shoes_have_distinct_front_and_profile_silhouettes():
    def shoe_image(side_view=False):
        image = Image.new("RGBA", (260, 180), (0, 0, 0, 0))
        pen = _Pen(ImageDraw.Draw(image), 90, 70, 220)
        _draw_shoe(pen, (0.0, -0.035), "#29252A", "#17151A", side_view=side_view)
        return image

    front = shoe_image()
    profile = shoe_image(side_view=True)
    assert front.getbbox() is not None
    assert profile.getbbox() is not None
    assert front.tobytes() != profile.tobytes()
    # The profile shoe projects farther forward than it does behind the ankle.
    assert profile.getchannel("A").getbbox()[2] - profile.getchannel("A").getbbox()[0] > 20

def test_front_torso_outline_has_shaped_shoulders_waist_and_hips():
    outline = _front_torso_outline()
    assert len(outline) == 12
    assert all(
        (round(-x, 6), y) in [(round(px, 6), py) for px, py in outline]
        for x, y in outline
    )
    chest_width = max(abs(x) for x, y in outline if y == 0.040)
    waist_width = max(abs(x) for x, y in outline if abs(y - 0.28 * 0.66) < 1e-9)
    hip_width = max(abs(x) for x, y in outline if y == 0.28)
    assert chest_width > waist_width
    assert hip_width > waist_width
    shifted = _front_torso_outline(0.08)
    assert all(abs((right[0] - left[0]) - 0.08) < 1e-9
               for left, right in zip(outline, shifted))


def test_neck_and_shoulder_transitions_render_in_front_and_profile_views():
    def render(view):
        image = Image.new("RGBA", (260, 300), (0, 0, 0, 0))
        draw_person(image, {
            "type": "person", "preset": "boy", "x": 130, "y": 286, "size": 190,
            "view": view, "expression": "neutral",
        }, 0.0)
        return image

    front = render("front")
    profile = render("side")
    assert front.getchannel("A").getbbox() is not None
    assert profile.getchannel("A").getbbox() is not None
    assert front.tobytes() != profile.tobytes()


def test_holding_hand_uses_curled_finger_grip_in_front_and_profile_views():
    def hand_image(side_view=False, pose="idle"):
        image = Image.new("RGBA", (260, 260), (0, 0, 0, 0))
        pen = _Pen(ImageDraw.Draw(image), 130, 70, 220)
        _draw_hand(pen, (0.0, 0.0), (0.0, -0.1), "#D99B78", "#29232A",
                   pose=pose, side_view=side_view)
        return image

    for side_view in (False, True):
        open_hand = hand_image(side_view, "idle")
        grip_hand = hand_image(side_view, "hold")
        assert open_hand.getbbox() is not None
        assert grip_hand.getbbox() is not None
        assert open_hand.tobytes() != grip_hand.tobytes()

def test_held_book_is_visibly_overlapped_by_gripping_fingers():
    image = Image.new("RGBA", (300, 360), (255, 255, 255, 255))
    draw_person(image, {
        "type": "person", "preset": "boy", "x": 150, "y": 340, "size": 190,
        "view": "front", "expression": "neutral", "hold": "book",
    }, 0.0)

    # The book is centred on the right wrist. Skin pixels inside its expected
    # footprint prove the fingers cross the prop's near edge in the composite.
    skin = (241, 194, 155)
    book_red = (217, 72, 95)
    grip_region = image.crop((166, 255, 196, 290)).convert("RGB")
    pixels = list(grip_region.getdata())
    assert sum(1 for pixel in pixels if pixel == book_red) > 20
    assert sum(1 for pixel in pixels if pixel == skin) > 3



def test_front_head_outline_has_symmetric_cheeks_and_tapered_jaw():
    outline = _front_head_outline()
    assert len(outline) >= 16
    assert outline[0] == (0.0, -1.0)
    assert outline[9] == (0.0, 1.06)
    assert all((x, y) in outline for x, y in [(-px, py) for px, py in outline])
    cheek_width = max(abs(x) for x, y in outline if 0.15 <= y <= 0.35)
    jaw_width = max(abs(x) for x, y in outline if y >= 0.9)
    assert cheek_width > jaw_width * 1.7
