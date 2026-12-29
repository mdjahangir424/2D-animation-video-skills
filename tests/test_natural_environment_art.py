from PIL import Image

from environments import draw_environment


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

def test_river_boat_has_wooden_hull_planks_and_highlights():
    frame = _scene("river", 0.0).convert("RGB")
    colors = set(frame.getdata())
    assert (166, 109, 63) in colors  # warm wooden hull
    assert (216, 168, 117) in colors  # raised gunwale highlight
    assert (77, 53, 39) in colors  # dark hull underside
    first, second = _scene("river", 0.0), _scene("river", 0.0)
    assert first is not second
    assert first.tobytes() == second.tobytes()

def test_river_boat_stays_inside_frame_throughout_scene():
    for t in (0, 15, 30, 45, 60):
        frame = _scene("river", t).convert("RGB")
        wood_pixels = [
            (x, y)
            for y in range(frame.height)
            for x in range(frame.width)
            if frame.getpixel((x, y)) == (166, 109, 63)
        ]
        assert wood_pixels, f"boat wood is missing at t={t}"
        xs = [point[0] for point in wood_pixels]
        assert min(xs) > 80, f"boat clips left edge at t={t}"
        assert max(xs) < frame.width - 20, f"boat clips right edge at t={t}"
