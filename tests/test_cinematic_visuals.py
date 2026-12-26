from PIL import Image
import importlib.util
from pathlib import Path
import pytest
from environments import GROUND, draw_environment

spec = importlib.util.spec_from_file_location("render_cinematic", Path(__file__).parents[1] / "render.py")
render = importlib.util.module_from_spec(spec)
spec.loader.exec_module(render)


def test_gradient_background_has_distinct_top_and_bottom():
    frame = Image.new("RGBA", (40, 80), (0, 0, 0, 255))
    render.draw_background(frame, {"type": "gradient", "top": "#102040", "bottom": "#E0A060"})
    assert frame.getpixel((20, 0))[:3] != frame.getpixel((20, 79))[:3]


def test_flat_background_remains_supported():
    frame = Image.new("RGBA", (20, 20), (0, 0, 0, 255))
    render.draw_background(frame, "#123456")
    assert frame.getpixel((10, 10))[:3] == (18, 52, 86)


def test_unknown_background_type_is_rejected():
    frame = Image.new("RGBA", (20, 20), (0, 0, 0, 255))
    import pytest
    with pytest.raises(ValueError, match="Unsupported background"):
        render.draw_background(frame, {"type": "noise"})


def _scene(animals):
    return {"duration": 3, "objects": animals, "captions": [{"start": 0, "end": 3, "text": "গরুটা মাঠে"}]}


def test_caption_moves_up_instead_of_covering_an_animal():
    cow = {"type": "animal", "name": "cow", "x": 640, "y": 670, "size": 200}
    assert render.caption_at_top(_scene([cow]), (1280, 720), 1.0)
    assert not render.caption_at_top(_scene([]), (1280, 720), 1.0)
    assert not render.caption_at_top(_scene([dict(cow, x=60, size=100)]), (1280, 720), 1.0)


@pytest.mark.parametrize("name", ["river", "beach"])
@pytest.mark.parametrize("size", [(1280, 720), (720, 1280)])
def test_no_water_where_characters_stand(name, size):
    frame = Image.new("RGBA", size)
    draw_environment(frame, name, 1.0)
    ground = int(size[1] * GROUND) + 1
    for x in range(0, size[0], 40):
        for y in (ground, int(size[1] * 0.84)):
            r, g, b = frame.getpixel((x, y))[:3]
            assert not (b > r + 40 and b > g), (x, y)


@pytest.mark.parametrize("portrait", [False, True])
def test_medium_shot_keeps_every_character_whole_and_feet_visible(portrait):
    w, h = (720, 1280) if portrait else (1280, 720)
    tall = 480 if portrait else 396
    people = [{"type": "person", "name": n, "x": w * s / 3, "y": h * 0.82, "size": tall}
              for s, n in ((1, "a"), (2, "b"))]
    for target in ("a", "b"):
        scene = {"duration": 3, "objects": people, "shots": [{"at": 0, "shot": "medium", "target": target}]}
        left, top, zoom = render.shot_view(scene, (w, h), 1.0)
        assert zoom > 1
        for person in people:
            assert left <= person["x"] - tall * 0.36 + 1e-6
            assert person["x"] + tall * 0.36 <= left + w / zoom + 1e-6
            assert (person["y"] - top) * zoom <= h * 0.84
            assert (person["y"] - tall - top) * zoom >= 0
