from PIL import Image, ImageDraw

from environments import draw_environment, draw_prop


def _scene(name, t=0.0):
    frame = Image.new("RGBA", (480, 270), (0, 0, 0, 0))
    draw_environment(frame, name, t)
    return frame


def _assert_deterministic(name, t):
    first = _scene(name, t)
    second = _scene(name, t)
    assert first is not second
    assert first.tobytes() == second.tobytes()


def test_natural_environment_presets_render_complete_frames():
    for name in ("park", "village", "river", "market", "field"):
        frame = _scene(name)
        assert frame.size == (480, 270)
        assert frame.getbbox() is not None


def test_static_environment_details_are_deterministic():
    _assert_deterministic("park", 1.0)
    _assert_deterministic("village", 1.0)


def test_river_highlights_move_without_changing_frame_geometry():
    first, later = _scene("river", 0.0), _scene("river", 0.7)
    assert first.size == later.size
    assert first.tobytes() != later.tobytes()


def test_market_stalls_have_layered_canopies_counters_and_produce():
    frame = _scene("market")
    colors = set(frame.convert("RGB").getdata())
    assert (217, 83, 79) in colors  # red canopy cloth
    assert (247, 241, 227) in colors  # light canopy cloth
    assert (118, 80, 57) in colors  # counter fascia
    assert (228, 87, 46) in colors  # produce
    assert (249, 220, 160) in colors  # produce highlights
    assert len(colors) > 40


def test_market_stall_artwork_is_deterministic_at_fixed_time():
    _assert_deterministic("market", 2.0)



def test_house_prop_has_distinct_roof_wall_window_and_door_materials():
    frame = Image.new("RGBA", (320, 240), (255, 255, 255, 255))
    draw_prop(ImageDraw.Draw(frame), "house", 160, 205, 130)
    rgb = frame.convert("RGB")
    colors = set(rgb.getdata())
    assert (198, 106, 76) in colors  # roof plane
    assert (142, 201, 232) in colors  # window glass
    assert (139, 91, 60) in colors  # door panel
    assert len(colors) > 12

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
