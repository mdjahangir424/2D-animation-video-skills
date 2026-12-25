import pytest
from PIL import Image

import animals
import app
import environments
import render
import weather


def frame(env, t=1.0, **kw):
    im = Image.new("RGBA", (320, 180))
    environments.draw_environment(im, env, t, **kw)
    return im


@pytest.mark.parametrize("name", animals.NAMES)
def test_animals_draw_and_mirror(name):
    def draw(**extra):
        layer = Image.new("RGBA", (400, 400))
        animals.draw_animal(layer, {"name": name, "x": 200, "y": 350, "size": 220, **extra}, 0.3)
        return layer
    assert draw().getbbox()
    assert draw().tobytes() != draw(facing=-1).tobytes()


@pytest.mark.parametrize("kind", weather.WEATHER)
def test_weather_is_visible_and_deterministic(kind):
    a, b = frame("park"), frame("park")
    weather.draw_weather(a, kind, 1.0)
    weather.draw_weather(b, kind, 1.0)
    assert a.tobytes() == b.tobytes() != frame("park").tobytes()


@pytest.mark.parametrize("name", environments.OUTDOOR)
def test_pan_moves_outdoor_scenery(name):
    assert frame(name, scroll=0).tobytes() != frame(name, scroll=90).tobytes()


def test_day_turns_into_night():
    assert weather.time_tint({"from": "day", "to": "night"}, 0) == weather.TIMES["day"]
    assert weather.time_tint({"from": "day", "to": "night"}, 1) == weather.TIMES["night"]
    scene = {"duration": 2, "environment": "park", "time": {"from": "day", "to": "night"}}
    early = render.render_frame({}, scene, (320, 180), 0.0)
    late = render.render_frame({}, scene, (320, 180), 1.99)
    assert sum(late.getpixel((5, 5))[:3]) < sum(early.getpixel((5, 5))[:3]) / 1.5


def test_titles_are_not_darkened_at_night():
    scene = {"duration": 2, "background": "#000000", "time": "night",
             "objects": [{"type": "text", "x": 160, "y": 90, "text": "সমাপ্ত", "size": 60, "color": "#FFFFFF"}]}
    out = render.render_frame({}, scene, (320, 180), 1.0)
    assert max(high for _, high in out.convert("RGB").getextrema()) == 255


@pytest.mark.parametrize("bad", [{"weather": "hail"}, {"time": "noon"}, {"objects": [{"type": "animal", "name": "lion"}]}])
def test_bad_values_are_rejected(bad):
    with pytest.raises(ValueError):
        render.validate({"scenes": [{"duration": 1, **bad}]})


def test_app_passes_weather_and_time():
    cfg = app.build_scene_config("গল্প।", "voice.wav", 2.0, weather="rain", time_of_day="night")
    assert cfg["scenes"][0]["weather"] == "rain" and cfg["scenes"][0]["time"] == "night"


def test_closeup_follows_target_while_panning():
    scene = {"duration": 4, "shots": [{"shot": "closeup"}],
             "objects": [{"type": "person", "x": 900, "y": 650, "size": 380}]}
    left, _, zoom = render.shot_view(scene, (1280, 720), 1.0, scroll=500)
    assert left + 1280 / zoom / 2 == pytest.approx(400)
