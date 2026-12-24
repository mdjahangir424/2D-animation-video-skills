from PIL import Image
import importlib.util
from pathlib import Path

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
