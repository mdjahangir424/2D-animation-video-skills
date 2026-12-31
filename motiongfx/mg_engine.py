"""Animate, composite and export motion-graphics projects."""
from __future__ import annotations

import json
import math
import multiprocessing
import os
import random
import re
import shutil
import subprocess
import tempfile
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw, ImageEnhance, ImageFilter

import mg_templates
import render
import sfx
from mg_core import color, ease, keyframed, length, theme_of
from mg_draw import DRAWERS, gradient

FORMATS = {"16:9": (1920, 1080), "9:16": (1080, 1920), "1:1": (1080, 1080), "4:5": (1080, 1350)}
IN_OUT = ("none", "fade", "slide_up", "slide_down", "slide_left", "slide_right", "zoom", "pop",
          "drop", "spin", "blur", "wipe_right", "wipe_left", "wipe_up", "wipe_down", "stretch")
LOOPS = ("float", "pulse", "rotate", "swing", "wiggle", "blink")
TRANSITIONS = ("cut", "fade", "crossfade", "slide", "push", "wipe", "iris", "zoom", "whip",
               "blinds", "glitch", "color_sweep")
BLENDS = ("normal", "add", "screen", "multiply")
BACKGROUNDS = ("solid", "gradient", "grid", "dots", "blobs", "rays", "transparent")
LAYER_TYPES = tuple(DRAWERS) + ("group",)
ANCHORS = {"center": (0.5, 0.5), "left": (0, 0.5), "right": (1, 0.5), "top": (0.5, 0),
           "bottom": (0.5, 1), "top_left": (0, 0), "top_right": (1, 0),
           "bottom_left": (0, 1), "bottom_right": (1, 1)}


# ---------------------------------------------------------------- project loading
def parse_srt(text):
    def seconds(stamp):
        h, m, s = stamp.replace(",", ".").split(":")
        return int(h) * 3600 + int(m) * 60 + float(s)
    cues = []
    for block in re.split(r"\n\s*\n", text.replace("\r", "").lstrip("\ufeff").strip()):
        lines = block.split("\n")
        for i, line in enumerate(lines):
            if "-->" in line:
                start, end = [seconds(part.strip().split()[0]) for part in line.split("-->")]
                cues.append({"start": start, "end": end, "text": "\n".join(lines[i + 1:])})
                break
    return cues


def frame_size(cfg):
    name = cfg.get("format", "16:9")
    if name not in FORMATS:
        raise ValueError(f"unknown format {name!r}; choose from {', '.join(FORMATS)}")
    scale = float(cfg.get("scale", 1.0))
    if not 0.1 <= scale <= 2:
        raise ValueError("scale must be between 0.1 and 2")
    return tuple(max(2, int(round(v * scale / 2)) * 2) for v in FORMATS[name])


def walk(layers):
    for layer in layers:
        yield layer
        yield from walk(layer.get("layers", []))


def load_project(source, base=None):
    """Read a project (path or dict), expand templates, resolve files and validate."""
    if isinstance(source, (str, os.PathLike)):
        path = Path(source)
        cfg = json.loads(path.read_text(encoding="utf-8"))
        base = path.resolve().parent
    else:
        cfg = json.loads(json.dumps(source))
        base = Path(base or ".").resolve()
    theme_of(cfg)
    fps = cfg.setdefault("fps", 30)
    if fps not in (24, 25, 30, 50, 60):
        raise ValueError("fps must be 24, 25, 30, 50 or 60")
    frame_size(cfg)
    if not cfg.get("scenes"):
        raise ValueError("a project needs at least one scene")

    def fix(value):
        found = Path(value) if Path(value).is_file() else base / value
        if not found.is_file():
            raise FileNotFoundError(f"file not found: {value}")
        return str(found.resolve())

    for key in ("audio", "music", "font"):
        if cfg.get(key):
            cfg[key] = fix(cfg[key])
    brand = cfg.get("brand", {})
    for key in ("logo", "font"):
        if brand.get(key):
            brand[key] = fix(brand[key])
    if brand.get("font"):
        cfg.setdefault("font", brand["font"])
    if cfg.get("srt"):
        cfg["captions"] = cfg.get("captions", []) + parse_srt(Path(fix(cfg.pop("srt"))).read_text(encoding="utf-8"))

    cfg["scenes"] = [mg_templates.expand(scene, cfg) for scene in cfg["scenes"]]
    for number, scene in enumerate(cfg["scenes"], 1):
        where = f"scene {number}"
        if not float(scene.get("duration", 0)) > 0:
            raise ValueError(f"{where}: duration must be above 0")
        transition = scene.get("transition")
        if isinstance(transition, str):
            transition = scene["transition"] = {"type": transition}
        if transition and transition.get("type") not in TRANSITIONS:
            raise ValueError(f"{where}: unknown transition; choose from {', '.join(TRANSITIONS)}")
        background = scene.get("background", {})
        if isinstance(background, dict) and background.get("type", "gradient") not in BACKGROUNDS:
            raise ValueError(f"{where}: unknown background; choose from {', '.join(BACKGROUNDS)}")
        for sound in scene.get("sounds", []):
            if sound.get("name") not in sfx.NAMES:
                raise ValueError(f"{where}: unknown sound {sound.get('name')!r}; choose from {', '.join(sfx.NAMES)}")
        for layer in walk(scene.get("layers", [])):
            kind = layer.get("type")
            if kind not in LAYER_TYPES:
                raise ValueError(f"{where}: unknown layer type {kind!r}; choose from {', '.join(LAYER_TYPES)}")
            for side in ("in", "out"):
                spec = layer.get(side)
                if isinstance(spec, str):
                    spec = layer[side] = {"type": spec}
                if spec and spec.get("type") not in IN_OUT:
                    raise ValueError(f"{where}: unknown animation {spec.get('type')!r}; choose from {', '.join(IN_OUT)}")
                if spec:
                    ease(0.5, spec.get("ease", "out"))
            loop = layer.get("loop")
            if isinstance(loop, str):
                loop = layer["loop"] = {"type": loop}
            if loop and loop.get("type") not in LOOPS:
                raise ValueError(f"{where}: unknown loop; choose from {', '.join(LOOPS)}")
            if layer.get("blend", "normal") not in BLENDS:
                raise ValueError(f"{where}: unknown blend; choose from {', '.join(BLENDS)}")
            if layer.get("anchor", "center") not in ANCHORS:
                raise ValueError(f"{where}: unknown anchor; choose from {', '.join(ANCHORS)}")
            needed = {"text": "text", "counter": "to", "chart": "data", "image": "src", "video": "src"}.get(kind)
            if needed and needed not in layer:
                raise ValueError(f"{where}: a {kind} layer needs {needed!r}")
            if kind in ("image", "video"):
                layer["src"] = fix(layer["src"])
            if layer.get("font"):
                layer["font"] = fix(layer["font"])
    return cfg


# ---------------------------------------------------------------- backgrounds
def draw_background(spec, env, t):
    theme, w, h, unit = env["theme"], env["w"], env["h"], env["unit"]
    if isinstance(spec, str):
        spec = {"type": "solid", "color": spec}
    kind = spec.get("type", "gradient")
    if kind == "transparent":
        return Image.new("RGBA", (w, h), (0, 0, 0, 0))
    base = color(spec.get("color", "bg"), theme)
    if kind == "solid":
        return Image.new("RGBA", (w, h), base)
    colors = [color(c, theme) for c in spec.get("colors", ["bg", "bg2"])]
    angle = float(spec.get("angle", 60)) + t * float(spec.get("spin", 6))
    frame = gradient((w // 4 or 1, h // 4 or 1), colors, angle).resize((w, h), Image.Resampling.BILINEAR)
    if kind == "gradient":
        return frame
    over = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    draw = ImageDraw.Draw(over)
    tint = color(spec.get("accent", "primary"), theme, float(spec.get("strength", 0.18)))
    if kind == "grid":
        step = max(8, round(90 * unit))
        shift = (t * 30 * unit) % step
        for i in range(-1, w // step + 2):
            draw.line([(i * step + shift, 0), (i * step + shift, h)], fill=tint, width=max(1, round(2 * unit)))
        for i in range(-1, h // step + 2):
            draw.line([(0, i * step + shift), (w, i * step + shift)], fill=tint, width=max(1, round(2 * unit)))
    elif kind == "dots":
        step = max(8, round(64 * unit))
        shift = (t * 20 * unit) % step
        r = 4 * unit
        for x in range(0, w + step, step):
            for y in range(0, h + step, step):
                draw.ellipse([x - shift - r, y - r, x - shift + r, y + r], fill=tint)
    elif kind == "rays":
        cx, cy, reach = w / 2, h / 2, math.hypot(w, h)
        for i in range(12):
            a = i * math.tau / 12 + t * 0.15
            draw.polygon([(cx, cy), (cx + math.cos(a) * reach, cy + math.sin(a) * reach),
                          (cx + math.cos(a + 0.2) * reach, cy + math.sin(a + 0.2) * reach)], fill=tint)
    else:  # blobs: soft colour clouds drifting slowly, drawn small for speed
        small = Image.new("RGBA", (w // 8 or 1, h // 8 or 1), (0, 0, 0, 0))
        pen = ImageDraw.Draw(small)
        rng = random.Random(spec.get("seed", 3))
        for i in range(4):
            x = rng.random() * small.width + math.sin(t * 0.4 + i * 2) * small.width * 0.08
            y = rng.random() * small.height + math.cos(t * 0.3 + i) * small.height * 0.08
            r = min(small.size) * rng.uniform(0.25, 0.45)
            shade = color("primary" if i % 2 else "accent", theme, float(spec.get("strength", 0.3)))
            pen.ellipse([x - r, y - r, x + r, y + r], fill=shade)
        over = small.filter(ImageFilter.GaussianBlur(min(small.size) * 0.12)).resize((w, h), Image.Resampling.BILINEAR)
    frame.alpha_composite(over)
    return frame


# ---------------------------------------------------------------- layer animation
def apply_preset(state, spec, p, env):
    """Change `state` for an entrance at progress p (0 = not yet there, 1 = settled)."""
    kind = spec.get("type", "fade")
    if kind == "none":
        return
    unit = env["unit"]
    eased = ease(p, spec.get("ease", "out"))
    away = 1 - eased
    visible = max(0.0, min(1.0, p * 2.5))
    distance = float(spec.get("distance", 120)) * unit
    if kind == "fade":
        state["opacity"] *= max(0.0, min(1.0, eased))
    elif kind.startswith("slide_"):
        dx, dy = {"up": (0, 1), "down": (0, -1), "left": (1, 0), "right": (-1, 0)}[kind[6:]]
        state["x"] += dx * distance * away
        state["y"] += dy * distance * away
        state["opacity"] *= visible
    elif kind == "zoom":
        state["scale"] *= max(0.0, 0.6 + 0.4 * eased)
        state["opacity"] *= visible
    elif kind == "pop":
        state["scale"] *= max(0.0, ease(p, "back_out"))
        state["opacity"] *= visible
    elif kind == "drop":
        state["y"] -= (1 - ease(p, "bounce_out")) * distance * 3
        state["opacity"] *= visible
    elif kind == "spin":
        state["rotation"] += away * 180
        state["scale"] *= max(0.0, eased)
        state["opacity"] *= visible
    elif kind == "blur":
        state["blur"] += max(0.0, away) * 30 * unit
        state["opacity"] *= visible
    elif kind == "stretch":
        state["stretch"] *= max(0.0, eased)
    else:
        state["wipe"] = (kind[5:], max(0.0, min(1.0, eased)))


def layer_state(layer, env, t, duration):
    """Where and how the layer appears at scene time t, or None while it is off screen."""
    start = float(layer.get("start", 0))
    end = float(layer.get("end", duration))
    if not start <= t < end + 1e-9:
        return None
    local = t - start
    keys = layer.get("keyframes", {})
    value = {name: keyframed(frames, local) for name, frames in keys.items()}
    unit = env["unit"]
    state = {"x": length(value.get("x", layer.get("x", "50%")), env["box_w"], unit),
             "y": length(value.get("y", layer.get("y", "50%")), env["box_h"], unit),
             "scale": float(value.get("scale", layer.get("scale", 1))),
             "rotation": float(value.get("rotation", layer.get("rotation", 0))),
             "opacity": float(value.get("opacity", layer.get("opacity", 1))),
             "blur": float(value.get("blur", layer.get("blur", 0))) * unit,
             "stretch": 1.0, "wipe": None, "local": local,
             "values": {k: v for k, v in value.items() if k in ("progress", "w", "h", "size")}}
    enter, leave = layer.get("in"), layer.get("out")
    if enter:
        p = (local - float(enter.get("delay", 0))) / max(1e-6, float(enter.get("duration", 0.6)))
        if p < 0:
            return None
        if p < 1:
            apply_preset(state, enter, p, env)
    if leave:
        span = max(1e-6, float(leave.get("duration", 0.4)))
        p = (end - float(leave.get("delay", 0)) - t) / span
        if p < 1:
            apply_preset(state, dict(leave, ease=leave.get("ease", "out")), max(0.0, p), env)
            if p <= 0:
                return None
    loop = layer.get("loop")
    if loop:
        kind, speed = loop["type"], float(loop.get("speed", 1))
        amount = float(loop.get("amount", 1))
        wave = math.sin(local * speed * math.tau / 2)
        if kind == "float":
            state["y"] += wave * 14 * unit * amount
        elif kind == "pulse":
            state["scale"] *= 1 + wave * 0.05 * amount
        elif kind == "rotate":
            state["rotation"] += local * 45 * speed
        elif kind == "swing":
            state["rotation"] += wave * 6 * amount
        elif kind == "wiggle":
            state["x"] += math.sin(local * 23 * speed) * 4 * unit * amount
            state["rotation"] += math.sin(local * 31 * speed) * 1.5 * amount
        elif kind == "blink":
            state["opacity"] *= 1 if wave >= 0 else 0.2
    return state


def blend_onto(frame, tile, position, mode):
    """Composite `tile` with its top-left at `position`, clipped to the frame."""
    x, y = position
    left, top = max(0, -x), max(0, -y)
    right, bottom = min(tile.width, frame.width - x), min(tile.height, frame.height - y)
    if right <= left or bottom <= top:
        return
    part = tile.crop((left, top, right, bottom))
    at = (x + left, y + top)
    if mode == "normal":
        frame.alpha_composite(part, at)
        return
    region = frame.crop((at[0], at[1], at[0] + part.width, at[1] + part.height))
    op = {"add": ImageChops.add, "screen": ImageChops.screen, "multiply": ImageChops.multiply}[mode]
    mixed = op(region.convert("RGB"), part.convert("RGB")).convert("RGBA")
    mixed.putalpha(region.getchannel("A"))
    region.paste(mixed, (0, 0), part.getchannel("A"))
    frame.paste(region, at)


def halo(tile, spec, env, offset):
    """A blurred, tinted copy of the tile for shadows and glows."""
    radius = float(spec.get("blur", 18)) * env["unit"]
    pad = math.ceil(radius * 2.5)
    alpha = Image.new("L", (tile.width + 2 * pad, tile.height + 2 * pad), 0)
    alpha.paste(tile.getchannel("A"), (pad, pad))
    alpha = alpha.filter(ImageFilter.GaussianBlur(radius))
    r, g, b, a = color(spec.get("color", offset), env["theme"], float(spec.get("opacity", 0.55)))
    out = Image.new("RGBA", alpha.size, (r, g, b, 0))
    out.putalpha(alpha.point(lambda v: min(255, v * a // 255)))
    return out, pad


def draw_layer(frame, layer, env, t, duration):
    state = layer_state(layer, env, t, duration)
    if state is None or state["opacity"] <= 0.003 or state["scale"] <= 0.001 or state["stretch"] <= 0.001:
        return
    content = dict(layer, **state["values"])
    local = state["local"]
    if layer["type"] == "group":  # children share the group's box and move as one
        w = max(1, round(length(content.get("w", "100%"), env["box_w"], env["unit"])))
        h = max(1, round(length(content.get("h", "100%"), env["box_h"], env["unit"])))
        tile = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        inner = dict(env, box_w=w, box_h=h)
        for child in layer.get("layers", []):
            draw_layer(tile, child, inner, local, float(layer.get("end", duration)) - float(layer.get("start", 0)))
    else:
        tile = DRAWERS[layer["type"]](content, env, local)
    full = layer["type"] == "particles"
    if state["wipe"]:
        side, p = state["wipe"]
        box = {"right": (0, 0, p, 1), "left": (1 - p, 0, 1, 1),
               "down": (0, 0, 1, p), "up": (0, 1 - p, 1, 1)}[side]
        mask = Image.new("L", tile.size, 0)
        if p > 0:
            ImageDraw.Draw(mask).rectangle([box[0] * tile.width, box[1] * tile.height,
                                            box[2] * tile.width - 1 if box[2] * tile.width >= 1 else 0,
                                            box[3] * tile.height - 1 if box[3] * tile.height >= 1 else 0], fill=255)
        tile = tile.copy()
        tile.putalpha(ImageChops.multiply(tile.getchannel("A"), mask))
    sx, sy = state["scale"] * state["stretch"], state["scale"]
    if abs(sx - 1) > 1e-3 or abs(sy - 1) > 1e-3:
        tile = tile.resize((max(1, round(tile.width * sx)), max(1, round(tile.height * sy))), Image.Resampling.BICUBIC)
    ax, ay = ANCHORS[layer.get("anchor", "center")]
    cx = state["x"] + (0.5 - ax) * tile.width
    cy = state["y"] + (0.5 - ay) * tile.height
    if full:
        cx, cy = frame.width / 2, frame.height / 2
    if state["rotation"] % 360:
        tile = tile.rotate(-state["rotation"], Image.Resampling.BICUBIC, expand=True)
    if state["blur"] > 0.3:
        pad = math.ceil(state["blur"] * 2)
        wider = Image.new("RGBA", (tile.width + 2 * pad, tile.height + 2 * pad), (0, 0, 0, 0))
        wider.paste(tile, (pad, pad))
        tile = wider.filter(ImageFilter.GaussianBlur(state["blur"]))
    opacity = min(1.0, state["opacity"])
    if opacity < 1:
        tile = tile.copy()
        tile.putalpha(tile.getchannel("A").point(lambda v: round(v * opacity)))
    x, y = round(cx - tile.width / 2), round(cy - tile.height / 2)
    for key, default in (("shadow", "#000000"), ("glow", "primary")):
        if layer.get(key):
            spec = layer[key] if isinstance(layer[key], dict) else {}
            back, pad = halo(tile, spec, env, default)
            drop = round(float(spec.get("offset", 14 if key == "shadow" else 0)) * env["unit"])
            blend_onto(frame, back, (x - pad, y - pad + drop), "normal")
    blend_onto(frame, tile, (x, y), layer.get("blend", "normal"))


# ---------------------------------------------------------------- frame effects
def camera_view(frame, camera, t, duration, unit):
    """Push in, pan and shake across the finished scene."""
    if not camera:
        return frame
    keys = camera.get("keyframes", {})
    p = ease(t / duration, camera.get("ease", "in_out"))

    def pick(name, default):
        if name in keys:
            return float(keyframed(keys[name], t))
        a = float(camera.get(name, default))
        return a + (float(camera.get(name + "_to", a)) - a) * p

    zoom = max(1.0, pick("zoom", 1.0))
    cx, cy = frame.width / 2 + pick("x", 0) * unit, frame.height / 2 + pick("y", 0) * unit
    shake = float(camera.get("shake", 0)) * unit
    if shake:
        zoom = max(zoom, 1 + 2.5 * shake / min(frame.size))
        cx += math.sin(t * 47) * shake
        cy += math.cos(t * 59) * shake
    w, h = frame.width / zoom, frame.height / zoom
    left = max(0, min(frame.width - w, cx - w / 2))
    top = max(0, min(frame.height - h, cy - h / 2))
    return frame.resize(frame.size, Image.Resampling.BICUBIC, box=(left, top, left + w, top + h))


def finish(frame, effects, env, index):
    """Colour grade, vignette and film grain over the whole frame."""
    if not effects:
        return frame
    alpha = frame.getchannel("A")
    out = frame.convert("RGB")
    for key, enhancer in (("brightness", ImageEnhance.Brightness), ("contrast", ImageEnhance.Contrast),
                          ("saturation", ImageEnhance.Color)):
        if key in effects:
            out = enhancer(out).enhance(float(effects[key]))
    if effects.get("vignette"):
        edge = Image.radial_gradient("L").resize(out.size)
        strength = float(effects["vignette"])
        mask = edge.point(lambda v: round(max(0, v - 100) * strength * 1.4))
        out = Image.composite(Image.new("RGB", out.size, "black"), out, mask)
    if effects.get("grain"):
        rng = random.Random(index)
        size = (out.width // 2, out.height // 2)
        noise = Image.frombytes("L", size, rng.randbytes(size[0] * size[1])).resize(out.size)
        out = Image.blend(out, Image.merge("RGB", (noise,) * 3), min(0.3, float(effects["grain"]) * 0.12))
    out = out.convert("RGBA")
    out.putalpha(alpha)
    return out


def caption_overlay(frame, cfg, env, t):
    style = cfg.get("caption_style", {})
    for cue in cfg.get("captions", []):
        if float(cue["start"]) <= t < float(cue["end"]):
            layer = {"type": "text", "text": cue["text"], "size": style.get("size", 46),
                     "max_width": "88%", "max_lines": 2, "color": style.get("color", "#FFFFFF"),
                     "box": {"color": style.get("box", "#000000B0"), "padding": 18, "radius": 18},
                     "y": style.get("y", "88%"), "in": {"type": "fade", "duration": 0.15},
                     "start": float(cue["start"]), "end": float(cue["end"])}
            draw_layer(frame, layer, env, t, float(cue["end"]))


def environment(cfg):
    w, h = frame_size(cfg)
    return {"w": w, "h": h, "box_w": w, "box_h": h, "unit": min(w, h) / 1080,
            "fps": cfg["fps"], "theme": theme_of(cfg), "font": cfg.get("font")}


def render_still(cfg, env, number, t):
    scene = cfg["scenes"][number]
    duration = float(scene["duration"])
    frame = draw_background(scene.get("background", {"type": "gradient"}), env, t)
    for layer in scene.get("layers", []):
        draw_layer(frame, layer, env, t, duration)
    return camera_view(frame, scene.get("camera"), t, duration, env["unit"])


def offsets(cfg):
    out, at = [], 0
    for scene in cfg["scenes"]:
        count = math.ceil(float(scene["duration"]) * cfg["fps"] - 1e-9)
        out.append((at, count))
        at += count
    return out


def transition_frame(previous, current, spec, p, env):
    mode = spec["type"]
    w, h = current.size
    q = ease(p, spec.get("ease", "in_out"))
    if mode == "crossfade":
        return Image.blend(previous, current, q)
    if mode == "fade":  # through a solid colour
        solid = Image.new("RGBA", (w, h), color(spec.get("color", "#000000"), env["theme"]))
        return Image.blend(previous, solid, p * 2) if p < 0.5 else Image.blend(solid, current, p * 2 - 1)
    if mode in ("slide", "push", "whip"):
        out = previous.copy()
        x = round(w * (1 - q))
        out.paste(current, (x, 0))
        if mode in ("push", "whip"):
            out.paste(previous, (x - w, 0))
        if mode == "whip":
            blur = math.sin(math.pi * p) * 0.12
            small = out.resize((max(1, round(w * (1 - blur * 7.5))), h), Image.Resampling.BILINEAR)
            out = small.resize((w, h), Image.Resampling.BILINEAR)
        return out
    if mode == "zoom":
        def zoomed(image, z):
            cw, ch = w / z, h / z
            return image.resize((w, h), Image.Resampling.BILINEAR,
                                box=((w - cw) / 2, (h - ch) / 2, (w + cw) / 2, (h + ch) / 2))
        return Image.blend(zoomed(previous, 1 + q * 0.6), zoomed(current, 1.6 - 0.6 * q), q)
    mask = Image.new("L", (w, h), 0)
    draw = ImageDraw.Draw(mask)
    if mode == "wipe":
        draw.rectangle([0, 0, round(w * q), h], fill=255)
    elif mode == "iris":
        r = math.hypot(w, h) / 2 * q
        draw.ellipse([w / 2 - r, h / 2 - r, w / 2 + r, h / 2 + r], fill=255)
    elif mode == "blinds":
        slat = h / 10
        for i in range(10):
            draw.rectangle([0, i * slat, w, i * slat + slat * q], fill=255)
    elif mode == "glitch":
        base = previous if p < 0.5 else current
        rng = random.Random(int(p * 1000))
        out = base.copy()
        power = math.sin(math.pi * p)
        for _ in range(14):
            top = rng.randrange(h)
            tall = rng.randint(2, max(3, h // 12))
            strip = base.crop((0, top, w, min(h, top + tall)))
            out.paste(strip, (round(rng.uniform(-0.12, 0.12) * w * power), top))
        red, green, blue, alpha = out.split()
        shift = round(w * 0.012 * power)
        return Image.merge("RGBA", (ImageChops.offset(red, shift, 0), green, ImageChops.offset(blue, -shift, 0), alpha))
    else:  # color_sweep: a band of colour crosses and leaves the new scene behind
        out = previous.copy()
        edge = w * 1.4 * q
        out.paste(current.crop((0, 0, max(0, min(w, round(edge - w * 0.4))), h)), (0, 0))
        ImageDraw.Draw(out).rectangle([edge - w * 0.4, 0, edge, h], fill=color(spec.get("color", "primary"), env["theme"]))
        return out
    return Image.composite(current, previous, mask)


def render_frame(cfg, env, index):
    """The finished frame at global frame `index`."""
    fps = cfg["fps"]
    for number, (first, count) in enumerate(offsets(cfg)):
        if index < first + count:
            break
    t = (index - first) / fps
    samples = max(1, min(8, int(cfg.get("motion_blur", 1))))
    frame = render_still(cfg, env, number, t)
    for i in range(1, samples):  # average moments inside a half-open shutter
        frame = Image.blend(frame, render_still(cfg, env, number, t + i / samples * 0.5 / fps), 1 / (i + 1))
    spec = cfg["scenes"][number].get("transition")
    if number and spec and spec["type"] != "cut":
        span = float(spec.get("duration", 0.6))
        if t < span:
            last = float(cfg["scenes"][number - 1]["duration"]) - 1 / fps
            frame = transition_frame(render_still(cfg, env, number - 1, max(0.0, last)), frame, spec, t / span, env)
    frame = finish(frame, cfg.get("effects"), env, index)
    caption_overlay(frame, cfg, env, index / fps)
    return frame


# ---------------------------------------------------------------- export
def extract_footage(cfg, work):
    """Turn every video layer's footage into numbered frames at the project's rate."""
    number = 0
    for scene in cfg["scenes"]:
        for layer in walk(scene.get("layers", [])):
            if layer["type"] != "video":
                continue
            number += 1
            folder = Path(work) / f"footage{number}"
            folder.mkdir()
            subprocess.run(["ffmpeg", "-loglevel", "error", "-ss", str(float(layer.get("trim", 0))),
                            "-t", str(float(scene["duration"])), "-i", layer["src"],
                            "-vf", f"fps={cfg['fps']}", "-q:v", "3", str(folder / "%06d.jpg")], check=True)
            layer["_frames"] = str(folder)


_JOB = None


def _start(cfg):
    global _JOB
    _JOB = (cfg, environment(cfg))


def _job(index):
    return render_frame(*_JOB, index).tobytes()


def frames(cfg, total):
    env = environment(cfg)
    workers = render.worker_count(total, (env["w"], env["h"]))
    if workers <= 1:
        for index in range(total):
            yield render_frame(cfg, env, index).tobytes()
        return
    with ProcessPoolExecutor(max_workers=workers, mp_context=multiprocessing.get_context("spawn"),
                             initializer=_start, initargs=(cfg,)) as pool:
        for first in range(0, total, workers * 3):  # bounded so long videos do not fill memory
            yield from pool.map(_job, range(first, min(total, first + workers * 3)))


def sound_events(cfg):
    """Scene sounds on the video timeline, plus transition swishes when `auto_sfx` is on."""
    events = []
    for number, (scene, (first, _)) in enumerate(zip(cfg["scenes"], offsets(cfg))):
        at = first / cfg["fps"]
        for sound in scene.get("sounds", []):
            events.append(dict(sound, at=at + float(sound.get("at", 0))))
        kind = (scene.get("transition") or {}).get("type")
        if cfg.get("auto_sfx") and number and kind not in (None, "cut"):
            events.append({"name": "whoosh", "at": at, "volume": 0.35})
    return events


def codec_arguments(suffix, alpha):
    if suffix == ".mp4":
        if alpha:
            raise ValueError("MP4 cannot hold transparency; export .mov or .webm")
        return ["-c:v", "libx264", "-crf", "18", "-pix_fmt", "yuv420p", "-movflags", "+faststart"]
    if suffix == ".mov":
        return ["-c:v", "prores_ks", "-profile:v", "4444", "-pix_fmt", "yuva444p10le" if alpha else "yuv444p10le"]
    if suffix == ".webm":
        return ["-c:v", "libvpx-vp9", "-b:v", "0", "-crf", "30", "-pix_fmt", "yuva420p" if alpha else "yuv420p"]
    raise ValueError("output must end in .mp4, .mov, .webm, .gif or be a folder ending in _png")


def preview(source, out, columns=3):
    """Contact sheet: three moments from every scene."""
    cfg = load_project(source)
    cfg["scale"] = min(float(cfg.get("scale", 1)), 0.5)
    with tempfile.TemporaryDirectory(prefix="mg_") as work:
        extract_footage(cfg, work)
        env = environment(cfg)
        width = 480 if env["w"] >= env["h"] else 270
        height = round(width * env["h"] / env["w"])
        rows = len(cfg["scenes"])
        sheet = Image.new("RGB", (width * columns, height * rows), "#777777")
        for row, (scene, (first, count)) in enumerate(zip(cfg["scenes"], offsets(cfg))):
            for col, p in enumerate((0.12, 0.5, 0.95)):
                frame = render_frame(cfg, env, first + min(count - 1, int(count * p)))
                thumb = frame.resize((width, height), Image.Resampling.LANCZOS)
                sheet.paste(thumb, (col * width, row * height), thumb)
        sheet.save(out)


def export(source, out):
    """Render a project to MP4, MOV, WebM, GIF or a PNG sequence."""
    cfg = load_project(source)
    target = Path(out)
    suffix = target.suffix.lower()
    plan = offsets(cfg)
    total = plan[-1][0] + plan[-1][1]
    seconds = total / cfg["fps"]
    env = environment(cfg)
    size = (env["w"], env["h"])
    alpha = any(isinstance(s.get("background"), dict) and s["background"].get("type") == "transparent"
                for s in cfg["scenes"])
    target.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="mg_", dir=target.parent) as work:
        extract_footage(cfg, work)
        if target.name.endswith("_png"):
            target.mkdir(exist_ok=True)
            for index, data in enumerate(frames(cfg, total)):
                Image.frombytes("RGBA", size, data).save(target / f"{index:05d}.png")
            return target
        silent = Path(work) / f"video{suffix}"
        raw = ["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgba",
               "-s", f"{size[0]}x{size[1]}", "-r", str(cfg["fps"]), "-i", "-", "-an"]
        if suffix == ".gif":
            chain = "fps=15,scale='min(720,iw)':-1:flags=lanczos,split[a][b];[a]palettegen[p];[b][p]paletteuse"
            command = raw + ["-filter_complex", chain, str(silent)]
        else:
            command = raw + codec_arguments(suffix, alpha) + [str(silent)]
        with open(Path(work) / "ffmpeg.log", "w+b") as log:
            process = subprocess.Popen(command, stdin=subprocess.PIPE, stderr=log)
            try:
                for data in frames(cfg, total):
                    process.stdin.write(data)
                process.stdin.close()
            except BrokenPipeError:
                pass
            except BaseException:
                process.kill()
                raise
            if process.wait():
                log.seek(0)
                raise RuntimeError("FFmpeg failed: " + log.read().decode("utf-8", "replace")[-600:])
        events = sound_events(cfg)
        final = silent
        if (events or cfg.get("audio") or cfg.get("music")) and suffix != ".gif":
            if suffix == ".webm":
                raise ValueError("sound is supported in .mp4 and .mov; export one of those")
            effects = None
            if events:
                effects = Path(work) / "effects.wav"
                sfx.write_track(effects, events, seconds)
            final = Path(work) / f"mixed{suffix}"
            render.mux_audio(silent, cfg, seconds, final, effects)
        shutil.move(str(final), str(target))
    return target
