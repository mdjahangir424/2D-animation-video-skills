import importlib.util
from pathlib import Path

spec = importlib.util.spec_from_file_location("render", Path(__file__).parents[1] / "render.py")
render = importlib.util.module_from_spec(spec)
spec.loader.exec_module(render)

def test_easing_bounds():
    assert render.ease(-1) == 0
    assert render.ease(2) == 1

def test_linear_easing():
    assert render.ease(0.25, "linear") == 0.25

def test_scene_validation():
    cfg = {"width": 640, "height": 360, "fps": 24,
           "scenes": [{"duration": 2, "objects": [{"type": "circle", "x": 10, "y": 10, "r": 5}]}]}
    assert render.validate(cfg) == (640, 360, 24)

def test_invalid_scene_rejected():
    try:
        render.validate({"scenes": []})
    except ValueError:
        return
    raise AssertionError("empty scenes should be rejected")
