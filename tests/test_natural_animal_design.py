from PIL import Image

from animals import NAMES, draw_animal


def _render(kind, t=0.4):
    layer = Image.new("RGBA", (420, 320), (0, 0, 0, 0))
    draw_animal(layer, {"name": kind, "x": 210, "y": 270, "size": 180,
                        "color": "#B9784B"}, t)
    return layer


def test_every_supported_animal_renders_nonempty_artwork():
    for kind in NAMES:
        image = _render(kind)
        assert image.getbbox() is not None, kind


def test_dog_cat_and_goat_have_distinct_species_silhouettes():
    dog, cat, goat = (_render(kind) for kind in ("dog", "cat", "goat"))
    assert dog.tobytes() != cat.tobytes()
    assert dog.tobytes() != goat.tobytes()
    assert cat.tobytes() != goat.tobytes()


def test_cat_tail_and_dog_tail_have_temporal_motion():
    for kind in ("cat", "dog"):
        assert _render(kind, 0.1).tobytes() != _render(kind, 0.6).tobytes()
