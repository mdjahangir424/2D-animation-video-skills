from PIL import Image, ImageDraw

from environments import draw_environment, draw_prop


def _scene(name, t=0.0):
    frame = Image.new("RGBA", (480, 270), (0, 0, 0, 0))
    draw_environment(frame, name, t)
    return frame


def test_natural_environment_presets_render_complete_frames():
    for name in ("park", "village", "river", "market", "field"):
        frame = _scene(name)
        assert frame.size == (480, 270)
        assert frame.getbbox() is not None


def test_static_environment_details_are_deterministic():
    assert _scene("park", 1.0).tobytes() == _scene("park", 1.0).tobytes()
    assert _scene("village", 1.0).tobytes() == _scene("village", 1.0).tobytes()


def test_river_highlights_move_without_changing_frame_geometry():
    first, later = _scene("river", 0.0), _scene("river", 0.7)
    assert first.size == later.size
    assert first.tobytes() != later.tobytes()



def test_house_prop_has_distinct_roof_wall_window_and_door_materials():
    frame = Image.new("RGBA", (320, 240), (255, 255, 255, 255))
    draw_prop(ImageDraw.Draw(frame), "house", 160, 205, 130)
    rgb = frame.convert("RGB")
    colors = set(rgb.getdata())
    assert (198, 106, 76) in colors  # roof plane
    assert (142, 201, 232) in colors  # window glass
    assert (139, 91, 60) in colors  # door panel
    assert len(colors) > 12
