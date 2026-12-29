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
    assert _scene("market", 2.0).tobytes() == _scene("market", 2.0).tobytes()
