import _paths  # noqa: F401
import cast
import story
from PIL import Image

import render


def test_fifty_distinct_working_people():
    assert len(cast.CAST) == 50
    assert len(set(cast.LABELS.values())) == 50
    assert set(cast.CAST) <= set(render.PRESETS)


def test_every_character_looks_different():
    seen = set()
    for key in cast.CAST:
        layer = Image.new("RGBA", (300, 360), (0, 0, 0, 0))
        render.draw_person(layer, {"type": "person", "preset": key, "x": 150, "y": 340, "size": 260}, 0.5)
        seen.add(layer.tobytes())
    assert len(seen) == 50


def test_a_script_can_cast_them():
    cfg = story.build("রহিমা = jele_ma\nকরিম = sewing_man\n@ river\nরহিমা: এসো।\nকরিম: আসছি।\n")
    presets = {o["preset"] for o in cfg["scenes"][0]["objects"] if o.get("type") == "person"}
    assert presets == {"jele_ma", "sewing_man"}
