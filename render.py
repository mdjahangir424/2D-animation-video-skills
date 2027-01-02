#!/usr/bin/env python3
"""Render animated scenes from JSON to MP4. Requires Pillow and FFmpeg."""
from __future__ import annotations
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[0]))
import _paths  # noqa: E402,F401  (adds the project folders)

import array, json, math, multiprocessing, os, re, subprocess, sys, tempfile
from collections import deque
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont, features
ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
from lip_sync import viseme_at
from motion_diagnostics import validate_motion_timeline
from facial_performance import validate_facial_state
from body_mechanics import validate_body_state
from characters import draw_person, acting_at, PRESETS, POSES, EXPRESSIONS, VIEWS, GAITS, HOLDABLE, SIT_DROP
from environments import draw_environment, draw_prop, NAMES as ENVIRONMENTS, PROPS, OUTDOOR
from animals import draw_animal, NAMES as ANIMALS
import sfx
import audio_timeline
import audio_mastering
import audio_intelligence
import gait as gaitlib
import nature
from speech_shapes import natural_viseme
from conversation import direct
from weather import draw_weather, grade, time_tint, darkness, WEATHER, TIMES

BUNDLED_FONT = ROOT / "assets" / "fonts" / "NotoSansBengali.ttf"
OBJECT_TYPES = {"circle", "rect", "text", "person", "image", "prop", "bubble", "animal"}
# visible height and head-to-centre offset, both in units of character size
SHOTS = {"wide": None, "medium": (1.2, 0.56), "closeup": (0.82, 0.74), "two_shot": (1.18, 0.62), "over_shoulder": (1.12, 0.62)}
TWO_SCENE_TRANSITIONS = {"crossfade", "slide", "wipe", "iris"}

def bengali_text_shaping_available():
    """Whether Pillow was built with libraqm/HarfBuzz support for complex scripts."""
    try:
        return bool(features.check_feature("raqm"))
    except (AttributeError, ValueError):
        return False


def load_font(path, size, weight="Regular"):
    candidates = [path] if path else []
    candidates += [str(BUNDLED_FONT), "NotoSansBengali-Regular.ttf", "Nirmala.ttf", "DejaVuSans.ttf"]
    # Bengali conjuncts and vowel signs require a shaping engine. Explicitly
    # select RAQM when available instead of silently using Pillow's BASIC layout.
    layout = (ImageFont.Layout.RAQM if bengali_text_shaping_available()
              else ImageFont.Layout.BASIC)
    for candidate in candidates:
        try:
            font = ImageFont.truetype(candidate, size, layout_engine=layout)
        except OSError:
            continue
        try:
            font.set_variation_by_name(weight)
        except (OSError, ValueError, AttributeError):
            pass  # static fonts have a single weight
        return font
    return ImageFont.load_default()


def text_rendering_diagnostics():
    """Return actionable diagnostics for Bengali glyph shaping."""
    return {
        "raqm_available": bengali_text_shaping_available(),
        "engine": "libraqm/HarfBuzz" if bengali_text_shaping_available() else "Pillow BASIC",
        "warning": None if bengali_text_shaping_available() else (
            "This Pillow build lacks libraqm/HarfBuzz. Bengali conjuncts and "
            "vowel signs may render incorrectly; install a Pillow build with RAQM."
        ),
    }

def wrap_text(draw, text, font, max_width):
    """Word-wrap, keeping explicit line breaks."""
    lines = []
    for paragraph in str(text).split("\n"):
        line = ""
        for word in paragraph.split():
            test = (line + " " + word).strip()
            if line and draw.textlength(test, font=font) > max_width:
                lines.append(line); line = word
            else:
                line = test
        lines.append(line)
    return "\n".join(lines)

def ease(p, mode="smooth"):
    p=max(0.0,min(1.0,p))
    if mode=="linear": return p
    if mode=="ease_in": return p*p
    if mode=="ease_out": return 1-(1-p)*(1-p)
    if mode in ("ease_in_out", "smooth", "smoothstep"): return p*p*(3-2*p)
    if mode in ("ease_in_out_cubic", "cubic"): return 4*p*p*p if p < 0.5 else 1-((-2*p+2)**3)/2
    raise ValueError(f"Unsupported easing mode: {mode}")

def value_at(obj, t, duration):
    out=dict(obj)
    start=float(obj.get("start",0)); end=float(obj.get("end",duration))
    p=ease((t-start)/max(end-start,1e-6),obj.get("easing","smooth"))
    for key,val in obj.get("to",{}).items():
        base=obj.get(key,val)
        if isinstance(base,(int,float)) and isinstance(val,(int,float)):
            out[key]=base+(val-base)*p
    return out

def load_audio_envelope(path, fps, sample_rate=8000):
    """Decode narration to a smoothed per-frame RMS envelope (language independent)."""
    result = subprocess.run(
        ["ffmpeg", "-v", "error", "-i", str(path), "-f", "s16le", "-ac", "1",
         "-ar", str(sample_rate), "-"],
        capture_output=True, check=True
    )
    samples = array.array("h")
    samples.frombytes(result.stdout[:len(result.stdout) - len(result.stdout) % 2])
    if sys.byteorder != "little":
        samples.byteswap()
    window = max(1, sample_rate // fps)
    levels = []
    previous = 0.0
    for start in range(0, len(samples), window):
        chunk = samples[start:start + window]
        if not chunk:
            break
        rms = math.sqrt(sum(value * value for value in chunk) / len(chunk))
        raw = max(0.0, min(1.0, (rms - 350.0) / 4200.0))
        previous = previous * 0.35 + raw * 0.65
        levels.append(previous)
    return levels


def rgba(color, opacity=1):
    c=Image.new("RGBA",(1,1),color).getpixel((0,0))
    return (*c[:3],max(0,min(255,int(255*opacity))))

def apply_camera(frame, camera, t, duration):
    """Apply an animated pan/zoom camera; x/y are pixel offsets from frame center."""
    if not camera:
        return frame
    start=float(camera.get("start",0)); end=float(camera.get("end",duration))
    p=ease((t-start)/max(end-start,1e-6),camera.get("easing","smooth"))
    origin=camera.get("from",{})
    target=camera.get("to",{})
    cx=frame.width/2 + float(origin.get("x",0)) + (float(target.get("x",origin.get("x",0)))-float(origin.get("x",0)))*p
    cy=frame.height/2 + float(origin.get("y",0)) + (float(target.get("y",origin.get("y",0)))-float(origin.get("y",0)))*p
    z0=float(origin.get("zoom",1)); z1=float(target.get("zoom",z0))
    zoom=z0+(z1-z0)*p
    if not 0.1 <= zoom <= 4:
        raise ValueError("Camera zoom must be between 0.1 and 4")
    cw,ch=frame.width/zoom,frame.height/zoom
    crop=frame.crop((cx-cw/2,cy-ch/2,cx+cw/2,cy+ch/2))
    return crop.resize(frame.size,Image.Resampling.BICUBIC)


def apply_transition(frame, transition, t, duration):
    """Fade a scene in and out through black to create a clean scene transition."""
    if not transition:
        return frame
    if isinstance(transition,str):
        transition={"type":transition}
    mode=transition.get("type","cut")
    if mode=="cut":
        return frame
    if mode!="fade":
        raise ValueError(f"Unsupported transition type: {mode}")
    fade=max(0.0,float(transition.get("duration",0.5)))
    if fade==0:
        return frame
    strength=min(1.0,max(0.0,t/fade),max(0.0,(duration-t)/fade))
    overlay=Image.new("RGBA",frame.size,(0,0,0,255))
    return Image.blend(overlay,frame,strength)



def draw_background(frame, background):
    """Draw a flat colour or a lightweight vertical gradient background."""
    if isinstance(background, str):
        frame.paste(Image.new("RGBA", frame.size, background))
        return
    if not isinstance(background, dict):
        raise ValueError("background must be a color string or gradient object")
    kind=background.get("type","gradient")
    if kind!="gradient":
        raise ValueError(f"Unsupported background type: {kind}")
    top=Image.new("RGBA",(1,1),background.get("top","#16233F")).getpixel((0,0))
    bottom=Image.new("RGBA",(1,1),background.get("bottom","#6B8FB3")).getpixel((0,0))
    bands=max(32,min(160,frame.height//8))
    d=ImageDraw.Draw(frame)
    for i in range(bands):
        p=i/max(1,bands-1)
        c=tuple(int(top[k]+(bottom[k]-top[k])*p) for k in range(3))
        y0=round(i*frame.height/bands)
        y1=round((i+1)*frame.height/bands)
        d.rectangle((0,y0,frame.width,y1),fill=(*c,255))
    # Atmospheric glow near the horizon.
    glow=background.get("glow")
    if glow:
        glow_layer=Image.new("RGBA",frame.size,(0,0,0,0))
        gd=ImageDraw.Draw(glow_layer)
        gx=float(glow.get("x",frame.width*.5)); gy=float(glow.get("y",frame.height*.58))
        radius=float(glow.get("radius",frame.width*.38))
        col=Image.new("RGBA",(1,1),glow.get("color","#FFFFFF")).getpixel((0,0))
        for j in range(10,0,-1):
            r=radius*j/10
            alpha=int(float(glow.get("opacity",0.10))*(11-j)/10*255)
            gd.ellipse((gx-r,gy-r,gx+r,gy+r),fill=(*col[:3],alpha))
        frame.alpha_composite(glow_layer)

def draw_object(frame, obj, t, duration, font_path):
    o=value_at(obj,t,duration); kind=o["type"]; x=o.get("x",0); y=o.get("y",0)
    opacity=float(o.get("opacity",1))
    layer=Image.new("RGBA",frame.size,(0,0,0,0)); d=ImageDraw.Draw(layer)
    color=rgba(o.get("color","#000000"),opacity)
    if kind=="circle":
        r=o["r"]; d.ellipse((x-r,y-r,x+r,y+r),fill=color)
    elif kind=="rect":
        w,h=o["w"],o["h"]; d.rectangle((x-w/2,y-h/2,x+w/2,y+h/2),fill=color)
    elif kind=="text":
        f=load_font(o.get("font",font_path),max(1,int(o.get("size",40))),o.get("weight","SemiBold"))
        text=o["text"]
        if o.get("max_width"):
            text=wrap_text(d,text,f,o["max_width"])
        reveal=float(o.get("typewriter",0))
        if reveal>0:  # reveal whole words so Bangla conjuncts are never split
            words=text.split(" ")
            text=" ".join(words[:max(1,math.ceil(len(words)*min(1.0,t/reveal)))])
        stroke=int(o.get("stroke",0))
        d.multiline_text((x,y),text,font=f,fill=color,anchor=o.get("anchor","mm"),
                         align=o.get("align","center"),spacing=o.get("spacing",8),
                         stroke_width=stroke,stroke_fill=rgba(o.get("stroke_color","#000000"),opacity))
    elif kind=="prop":
        draw_prop(d,o["name"],float(x),float(y),float(o.get("size",200)),t,o.get("color"))
        if opacity<1:
            layer.putalpha(layer.getchannel("A").point(lambda a:int(a*max(0,opacity))))
    elif kind=="animal":
        draw_animal(layer,o,t)
        if opacity<1:
            layer.putalpha(layer.getchannel("A").point(lambda a:int(a*max(0,opacity))))
    elif kind=="bubble":
        show,hide=float(o.get("show",0)),float(o.get("hide",duration))
        if not show<=t<hide:
            return
        draw_bubble(d,o,t-show,font_path,frame.size)
    elif kind=="person":
        draw_person(layer,o,t)
        if opacity < 1:
            alpha=layer.getchannel("A").point(lambda a: int(a*max(0,min(1,opacity))))
            layer.putalpha(alpha)
    elif kind=="image":
        path=Path(o["src"])
        if not path.exists(): raise FileNotFoundError(f"Image asset not found: {path}")
        im=Image.open(path).convert("RGBA").resize((int(o["w"]),int(o["h"])))
        if opacity<1: im.putalpha(im.getchannel("A").point(lambda a:int(a*opacity)))
        layer.alpha_composite(im,(int(x-o["w"]/2),int(y-o["h"]/2)))
    else: raise ValueError(f"Unknown object type: {kind}")
    frame.alpha_composite(layer)

def draw_bubble(d, o, age, font_path, frame_size):
    """Speech bubble centred on x/y with a tail pointing to tail_x/tail_y."""
    w, h = frame_size
    size = int(o.get("size", min(w, h) * 0.04))
    font = load_font(o.get("font", font_path), size, "SemiBold")
    text = wrap_text(d, o["text"], font, o.get("max_width", w * 0.6))
    box = d.multiline_textbbox((0, 0), text, font=font, spacing=8, align="center")
    pop = ease(age / 0.22, "ease_out")
    half_w = ((box[2] - box[0]) / 2 + size * 0.8) * pop
    half_h = ((box[3] - box[1]) / 2 + size * 0.7) * pop
    x, y = float(o["x"]), float(o["y"])
    fill = o.get("color", "#FFFFFF")
    if "tail_x" in o:
        tx, ty = float(o["tail_x"]), float(o.get("tail_y", y + half_h * 2))
        d.polygon([(x - half_w * 0.2, y + half_h * 0.6), (x + half_w * 0.2, y + half_h * 0.6), (tx, ty)], fill=fill)
    d.rounded_rectangle((x - half_w, y - half_h, x + half_w, y + half_h), radius=min(half_h, size * 1.2), fill=fill)
    if pop >= 0.99:
        d.multiline_text((x, y), text, font=font, fill=o.get("text_color", "#1F2430"),
                         anchor="mm", align="center", spacing=8)

def draw_captions(frame, captions, t, font_path, at_top=False):
    """Subtitle bar; the word being spoken is highlighted."""
    cap = next((c for c in captions if float(c["start"]) <= t < float(c["end"])), None)
    if not cap:
        return
    w, h = frame.size
    size = int(min(w, h) * 0.05)
    font = load_font(font_path, size, "Bold")
    layer = Image.new("RGBA", frame.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    lines = [line.split() for line in wrap_text(d, cap["text"], font, w * 0.84).split("\n")]
    total = sum(len(line) for line in lines)
    progress = (t - float(cap["start"])) / max(1e-6, float(cap["end"]) - float(cap["start"]))
    active = min(total - 1, int(progress * total))
    step = size * 1.5
    top = h * 0.05 if at_top else h * (0.90 if h < w else 0.86) - step * len(lines) / 2
    space = d.textlength(" ", font=font)
    widths = [sum(d.textlength(word, font=font) for word in line) + space * (len(line) - 1) for line in lines]
    half = max(widths) / 2 + size * 0.6
    d.rounded_rectangle((w / 2 - half, top - size * 0.3, w / 2 + half, top + step * len(lines) + size * 0.2),
                        radius=size * 0.5, fill=(10, 14, 28, 170))
    index = 0
    for row, (line, width) in enumerate(zip(lines, widths)):
        x = (w - width) / 2
        for word in line:
            d.text((x, top + step * row + step / 2), word, font=font, anchor="lm",
                   fill="#FFD84D" if index == active else "#FFFFFF")
            x += d.textlength(word, font=font) + space
            index += 1
    frame.alpha_composite(layer)

def pan_offset(sc, t):
    """How far the camera has moved sideways at `t`, in pixels."""
    pan=sc.get("pan") or {}
    start=float(pan.get("start",0)); end=float(pan.get("end",sc["duration"]))
    progress=ease((t-start)/max(end-start,1e-6),pan.get("easing","smooth"))
    return float(pan.get("from",0))+(float(pan.get("to",0))-float(pan.get("from",0)))*progress

def caption_at_top(sc, size, t):
    """True when the caption shown at `t` would cover an animal at the bottom of the frame.

    Decided once for the whole line, so a walking animal cannot make the text jump.
    """
    cap = next((c for c in sc.get("captions", []) if float(c["start"]) <= t < float(c["end"])), None)
    animals = [o for o in sc.get("objects", []) if o.get("type") == "animal"]
    if not cap or not animals:
        return False
    w, h = size
    duration = float(sc["duration"])
    band = h * (0.83 if h < w else 0.80)  # top edge of a bottom caption
    start, end = float(cap["start"]), float(cap["end"]) - 1e-3
    for when in (start, (start + end) / 2, end):
        scroll = pan_offset(sc, when)
        view = shot_view(sc, size, when, scroll)
        for animal in animals:
            o = value_at(animal, when, duration)
            x, y, s = float(o["x"]) - scroll, float(o["y"]), float(o.get("size", 160))
            if view:
                left, top, zoom = view
                x, y, s = (x - left) * zoom, (y - top) * zoom, s * zoom
            head = y - s * 0.8
            if y > band and head < h and x + s * 0.65 > w * 0.15 and x - s * 0.65 < w * 0.85:
                return True
    return False

def compose(previous, current, mode, p):
    """Blend the last frame of the previous scene into the current one."""
    w, h = current.size
    if mode == "crossfade":
        return Image.blend(previous, current, p)
    if mode == "slide":
        out = previous.copy()
        out.paste(previous, (-round(w * p), 0))
        out.paste(current, (w - round(w * p), 0))
        return out
    mask = Image.new("L", current.size, 0)
    d = ImageDraw.Draw(mask)
    if mode == "wipe":
        d.rectangle((0, 0, round(w * p), h), fill=255)
    else:  # iris
        r = p * math.hypot(w, h) / 2
        d.ellipse((w / 2 - r, h / 2 - r, w / 2 + r, h / 2 + r), fill=255)
    return Image.composite(current, previous, mask)

def validate(cfg):
    if not isinstance(cfg.get("scenes"),list) or not cfg["scenes"]:
        raise ValueError("scene JSON must contain a non-empty 'scenes' array")
    fps=int(cfg.get("fps",24)); w=int(cfg.get("width",1280)); h=int(cfg.get("height",720))
    if not (1<=fps<=60 and 16<=w<=3840 and 16<=h<=2160):
        raise ValueError("Use fps 1-60, width 16-3840 and height 16-2160")
    for i,sc in enumerate(cfg["scenes"]):
        if float(sc.get("duration",0))<=0: raise ValueError(f"Scene {i+1}: duration must be positive")
        transition=sc.get("transition")
        if isinstance(transition,dict) and float(transition.get("duration",0.5))<0:
            raise ValueError(f"Scene {i+1}: transition duration cannot be negative")
        camera=sc.get("camera")
        if camera:
            for state in (camera.get("from",{}),camera.get("to",{})):
                if not 0.1<=float(state.get("zoom",1))<=4:
                    raise ValueError(f"Scene {i+1}: camera zoom must be between 0.1 and 4")
        env=sc.get("environment")
        if env and env not in ENVIRONMENTS:
            raise ValueError(f"Scene {i+1}: unsupported environment {env!r}; choose from {', '.join(ENVIRONMENTS)}")
        for obj in sc.get("background_objects",[])+sc.get("objects",[]):
            kind=obj.get("type")
            if kind not in OBJECT_TYPES:
                raise ValueError(f"Scene {i+1}: unsupported object type {kind!r}")
            if kind=="animal" and obj.get("name") not in ANIMALS:
                raise ValueError(f"Scene {i+1}: unknown animal {obj.get('name')!r}; choose from {', '.join(ANIMALS)}")
            if kind=="prop" and obj.get("name") not in PROPS:
                raise ValueError(f"Scene {i+1}: unknown prop {obj.get('name')!r}")
            if kind=="person":
                if obj.get("preset","boy") not in PRESETS:
                    raise ValueError(f"Scene {i+1}: unknown character preset {obj['preset']!r}")
                phonemes = obj.get("phonemes", [])
                if not isinstance(phonemes, list):
                    raise ValueError(f"Scene {i+1}: person phonemes must be an array")
                previous_start, previous_end = -1.0, 0.0
                for phone in phonemes:
                    if not isinstance(phone, dict) or not str(phone.get("phoneme", "")).strip():
                        raise ValueError(f"Scene {i+1}: each phoneme needs a non-empty phoneme label")
                    try:
                        phone_start, phone_end = float(phone["start"]), float(phone["end"])
                    except (KeyError, TypeError, ValueError):
                        raise ValueError(f"Scene {i+1}: each phoneme needs numeric start and end") from None
                    if not math.isfinite(phone_start) or not math.isfinite(phone_end):
                        raise ValueError(f"Scene {i+1}: phoneme times must be finite numbers")
                    if phone_start < 0 or phone_end <= phone_start:
                        raise ValueError(f"Scene {i+1}: phoneme end must be after its non-negative start")
                    if phone_start < previous_start or phone_start < previous_end - 1e-6:
                        raise ValueError(f"Scene {i+1}: phoneme intervals must be sorted and non-overlapping")
                    if phone_end > float(sc["duration"]) + 1e-6:
                        raise ValueError(f"Scene {i+1}: phoneme timing exceeds scene duration")
                    previous_start, previous_end = phone_start, phone_end
                validate_motion_timeline(obj.get("actions", []), float(sc["duration"]))
                for state in [obj]+obj.get("actions",[]):
                    validate_facial_state(state)
                    validate_body_state(state)
                    for key,allowed in (("view",VIEWS),("gait",GAITS),("hold",(None,)+HOLDABLE)):
                        if key in state and state[key] not in allowed:
                            raise ValueError(f"Scene {i+1}: unknown {key} {state[key]!r}")
                    if not 0<=float(state.get("jump",0))<=0.6:
                        raise ValueError(f"Scene {i+1}: jump must be between 0 and 0.6")
                    if state.get("arm_pose","swing") not in POSES:
                        raise ValueError(f"Scene {i+1}: unknown arm_pose {state['arm_pose']!r}")
                    if state.get("expression","smile") not in EXPRESSIONS:
                        raise ValueError(f"Scene {i+1}: unknown expression {state['expression']!r}")
                    if "look" in state and (not math.isfinite(float(state["look"])) or not -40 <= float(state["look"]) <= 40):
                        raise ValueError(f"Scene {i+1}: look must be between -40 and 40 pixels")
                    if "head_nod" in state and (not math.isfinite(float(state["head_nod"])) or not -0.2 <= float(state["head_nod"]) <= 0.2):
                        raise ValueError(f"Scene {i+1}: head_nod must be between -0.2 and 0.2")
                    if "duration" in state and ("blink" in state or "head_nod" in state):
                        if not math.isfinite(float(state["duration"])) or float(state["duration"]) <= 0:
                            raise ValueError(f"Scene {i+1}: acting duration must be a positive finite number")
        if sc.get("weather") not in (None,)+WEATHER:
            raise ValueError(f"Scene {i+1}: unknown weather {sc['weather']!r}; choose from {', '.join(WEATHER)}")
        tod=sc.get("time","day")
        for moment in (tod.values() if isinstance(tod,dict) else [tod]):
            if moment not in TIMES:
                raise ValueError(f"Scene {i+1}: unknown time {moment!r}; choose from {', '.join(TIMES)}")
        names={o.get("name") for o in sc.get("objects",[]) if o.get("type")=="person"}
        for shot in sc.get("shots",[]):
            if shot.get("shot","wide") not in SHOTS:
                raise ValueError(f"Scene {i+1}: unknown shot {shot['shot']!r}; choose from {', '.join(SHOTS)}")
            if "target" in shot and shot["target"] not in names:
                raise ValueError(f"Scene {i+1}: shot target {shot['target']!r} is not a named person")
            if "target2" in shot and shot["target2"] not in names:
                raise ValueError(f"Scene {i+1}: second shot target {shot['target2']!r} is not a named person")
            if shot.get("shot") in ("two_shot", "over_shoulder") and (
                    not shot.get("target") or not shot.get("target2") or shot["target"] == shot["target2"]):
                raise ValueError(f"Scene {i+1}: {shot['shot']} requires two distinct named targets")
        if sc.get("mood","none") not in ("none",*sfx.MOODS):
            raise ValueError(f"Scene {i+1}: unknown mood {sc['mood']!r}")
        for sound in sc.get("sounds",[]):
            if sound.get("name") not in sfx.NAMES:
                raise ValueError(f"Scene {i+1}: unknown sound {sound.get('name')!r}; choose from {', '.join(sfx.NAMES)}")
            if not 0<=float(sound.get("at",0))<float(sc["duration"]):
                raise ValueError(f"Scene {i+1}: sound must start inside the scene")
        for cap in sc.get("captions",[]):
            if not float(cap["end"])>float(cap["start"]):
                raise ValueError(f"Scene {i+1}: caption end must be after start")
    return w,h,fps

def resolve_paths(cfg, base):
    """Relative asset paths work from the current folder or the JSON's folder."""
    def fix(value):
        if value and not Path(value).exists() and (base / value).exists():
            return str(base / value)
        return value
    for key in ("audio","music","font"):
        if cfg.get(key):
            cfg[key]=fix(cfg[key])
    for sc in cfg["scenes"]:
        for obj in sc.get("objects",[])+sc.get("background_objects",[]):
            if obj.get("src"):
                obj["src"]=fix(obj["src"])

def shot_view(sc, size, t, scroll=0.0):
    """(left, top, zoom) of the active close-up or medium shot, or None for wide."""
    active=None
    for shot in sorted(sc.get("shots",[]),key=lambda s:float(s.get("at",0))):
        if t>=float(shot.get("at",0)):
            active=shot
    framing=SHOTS.get((active or {}).get("shot","wide"))
    people=[o for o in sc.get("objects",[]) if o.get("type")=="person"]
    if not framing or not people:
        return None
    person=next((o for o in people if o.get("name")==active.get("target")),people[0])
    person=value_at(person,t,float(sc["duration"]))
    w,h=size; tall=float(person.get("size",180))
    if active.get("shot")=="medium":
        return medium_view(active,person,people,sc,size,t,scroll)
    zoom=max(1.0,min(4.0,h/(tall*framing[0]),w/(tall*0.6)))
    cx=float(person["x"])-scroll
    cy=float(person["y"])-tall*(framing[1]-SIT_DROP*acting_at(person,t)["sit"])
    if active.get("shot") in ("two_shot", "over_shoulder"):
        second=next((o for o in people if o.get("name")==active.get("target2")),None)
        if second is not None:
            second=value_at(second,t,float(sc["duration"]))
            x2=float(second["x"])-scroll
            cx=(cx+x2)/2
            span=abs(x2-(float(person["x"])-scroll))+tall*0.72
            zoom=min(zoom,max(1.0,w/max(span,1.0)))
            cy=(cy+(float(second["y"])-float(second.get("size",tall))*0.62))/2
    left=min(max(cx-w/zoom/2,0),w-w/zoom)
    top=min(max(cy-h/zoom/2,0),h-h/zoom)
    push=float(active.get("push",0))
    if push:
        zoom=min(4.0,zoom*(1+push*ease((t-float(active.get("at",0)))/3.0)))
        left=min(max(cx-w/zoom/2,0),w-w/zoom)
        top=min(max(cy-h/zoom/2,0),h-h/zoom)
    if active.get("shot")=="closeup":
        left=clear_of_others(left,w/zoom,person,people,sc,t,scroll)
        left=min(max(left,0),w-w/zoom)
    return left,top,zoom

BODY_HALF = 0.36   # half the width of a standing person, in units of size
FEET_LINE = {True: 0.83, False: 0.81}  # landscape, portrait: feet stay above the caption

def medium_view(active, person, people, sc, size, t, scroll):
    """Move in towards the speaker only as far as everyone stays whole, feet included."""
    w,h=size; duration=float(sc["duration"]); tall=float(person.get("size",180))
    feet=FEET_LINE[h<w]
    spans=[]
    for other in people:
        o=value_at(other,t,duration)
        x=float(o["x"])-scroll; half=float(o.get("size",tall))*BODY_HALF
        if 0<=x<=w:  # someone still outside the frame does not widen the shot
            spans.append((x-half,x+half))
    low=min((a for a,_ in spans),default=0.0); high=max((b for _,b in spans),default=w)
    zoom=min(4.0,h*feet/(tall*SHOTS["medium"][0]))
    push=float(active.get("push",0))
    zoom*=1+push*ease((t-float(active.get("at",0)))/3.0)
    zoom=max(1.0,min(zoom,w/max(high-low,1.0)))
    width,height=w/zoom,h/zoom
    left=float(person["x"])-scroll-width/2
    left=min(max(left,high-width),low)
    left=min(max(left,0),w-width)
    top=min(max(float(person["y"])-height*feet,0),h-height)
    return left,top,zoom

def clear_of_others(left, width, person, people, sc, t, scroll):
    """Slide a close-up sideways so a neighbour is not left half in the picture."""
    duration=float(sc["duration"]); tall=float(person.get("size",180))
    centre=float(person["x"])-scroll
    lowest,highest=centre+tall*BODY_HALF-width,centre-tall*BODY_HALF  # target stays whole
    for other in people:
        o=value_at(other,t,duration)
        x=float(o["x"])-scroll; half=float(o.get("size",tall))*BODY_HALF
        if x<centre:
            lowest=max(lowest,x+half)
        elif x>centre:
            highest=min(highest,x-half-width)
    if lowest<=highest:
        return min(max(left,lowest),highest)
    return left  # no room: keep the speaker centred

def reframe(obj, t, duration, view):
    """Move an object into shot coordinates; redrawing keeps edges sharp."""
    o=value_at(obj,t,duration); o.pop("to",None)
    left,top,z=view
    if o["type"]=="text":
        return o  # titles stay fixed on screen
    for key,offset in (("x",left),("tail_x",left),("y",top),("tail_y",top)):
        if key in o:
            o[key]=(o[key]-offset)*z
    if o["type"]!="bubble":
        for key,default in (("size",{"person":180,"animal":160}.get(o["type"],200)),("r",None),("w",None),("h",None)):
            if key in o or (key=="size" and default and o["type"] in ("person","prop","animal")):
                o[key]=o.get(key,default)*z
    return o

def render_frame(cfg, sc, size, t, level=0.0):
    """Render one finished frame (without transitions) at scene time t."""
    duration=float(sc["duration"]); font=cfg.get("font")
    frame=Image.new("RGBA",size,(0,0,0,255))
    scroll=pan_offset(sc,t)
    tint=time_tint(sc.get("time","day"),ease(t/duration))
    env=sc.get("environment")
    sky=None
    if env:
        draw_environment(frame,env,t,scroll,darkness(tint))
        sky=frame.info.pop("sky",None)
    else:
        draw_background(frame,sc.get("background","#FFFFFF"))
    for obj in sc.get("background_objects",[]):
        draw_object(frame,obj,t,duration,font)
    lamp=0.4 if env and (env not in OUTDOOR or env=="night") else 1.0  # rooms and city windows stay lit
    frame=grade(frame,tint,lamp)
    night=darkness(tint)
    if env in OUTDOOR and env!="night" and night>0.5:  # stars and moon glow, so paint them after grading
        nature.night_sky(frame,grade(sky.convert("RGBA"),tint,lamp).convert("RGB"),t,min(1.0,(night-0.5)*2.2))
        if env in ("village","field","river","forest","park") and night>0.75:
            nature.fireflies(frame,t,min(1.0,(night-0.75)*4))
    view=shot_view(sc,size,t,scroll)
    if view:
        left,top,z=view
        box=(left,top,left+size[0]/z,top+size[1]/z)
        frame=frame.resize(size,Image.Resampling.LANCZOS,box=box)
    actors=Image.new("RGBA",size,(0,0,0,0)); titles=[]
    for obj in direct(sc.get("objects",[])):
        if obj.get("type") in ("person","animal"):
            obj=dict(obj)
            # Walk and face the travel direction while x is animating.
            to_x=obj.get("to",{}).get("x")
            if to_x is not None and to_x!=obj.get("x"):
                moving=float(obj.get("start",0))<t<float(obj.get("end",duration))
                obj["walk"]=moving and obj.get("walk",True)
                if "facing" not in obj:
                    obj["facing"]=-1 if moving and to_x<obj["x"] else 1
                if moving and obj["type"]=="person" and "view" not in obj:
                    obj["view"]="side"  # people turn to face the way they are going
                if moving and obj["type"]=="person":
                    begin=float(obj.get("start",0)); stop=float(obj.get("end",duration))
                    done=value_at(obj,t,duration).get("x",obj["x"])
                    if obj.get("gait")!="run":
                        obj["_walk_phase"]=gaitlib.travel_phase(abs(done-obj["x"]),float(obj.get("size",180)))
            if obj["type"]=="animal":
                pass
            elif obj.get("phonemes"):
                obj["_viseme_state"]=viseme_at(t,obj["phonemes"])
            else:
                shape=natural_viseme(t,obj.get("mouth_text",[]),level if obj.get("lip_sync") else None)
                if shape:
                    obj["_viseme_state"]=shape
                elif obj.get("lip_sync"):
                    obj["_audio_level"]=level
        if obj.get("type") in ("text","bubble"):
            titles.append(obj)  # drawn after grading and weather so they stay readable
            continue
        if scroll:  # the world moves under the panning camera
            obj=value_at(obj,t,duration); obj.pop("to",None)
            obj["x"]=obj.get("x",0)-scroll
        if view:
            obj=reframe(obj,t,duration,view)
        draw_object(actors,obj,t,duration,font)
    frame.alpha_composite(grade(actors,tint,0.6*lamp))  # lighter than the background so faces read
    if sc.get("weather"):
        draw_weather(frame,sc["weather"],t,float(sc.get("weather_amount",1)))
    for obj in titles:
        if view:
            obj=reframe(obj,t,duration,view)
        draw_object(frame,obj,t,duration,font)
    if not view:
        frame=apply_camera(frame,sc.get("camera"),t,duration)
    draw_captions(frame,sc.get("captions",[]),t,font,caption_at_top(sc,size,t))  # captions ignore camera moves
    return frame

def footstep_events(sc, offset=0.0):
    """One soft step for each heel strike of every person walking across the scene."""
    events=[]
    for obj in sc.get("objects",[]):
        to_x=obj.get("to",{}).get("x")
        if obj.get("type")!="person" or to_x is None or to_x==obj.get("x") or obj.get("gait")=="run":
            continue
        duration=float(sc["duration"]); begin=float(obj.get("start",0)); stop=float(obj.get("end",duration))
        previous=0; t=begin
        while t<min(stop,duration):
            done=value_at(obj,t,duration).get("x",obj["x"])
            steps=int(gaitlib.travel_phase(abs(done-obj["x"]),float(obj.get("size",180)))/math.pi+0.5)
            if steps>previous:
                events.append({"name":"step","at":offset+t,"volume":0.45})
                previous=steps
            t+=1/48
    return events


def sound_events(cfg):
    """Scene-relative sounds placed on the video's timeline."""
    events, offset, fps = [], 0.0, int(cfg.get("fps",24))
    for sc in cfg["scenes"]:
        duration=float(sc["duration"])
        for sound in sc.get("sounds",[]):
            event=dict(sound, at=offset+float(sound.get("at",0)))
            if sound["name"] in sfx.AMBIENT:  # ambience stops with its scene
                event["duration"]=min(float(sound.get("duration",duration)), duration-float(sound.get("at",0)))
            events.append(event)
        if cfg.get("auto_foley"):
            if offset and sc.get("transition"):  # a soft swish carries the viewer into the next scene
                events.append({"name":"whoosh","at":offset,"volume":0.3})
            events+=footstep_events(sc,offset)
        offset+=math.ceil(duration*fps)/fps
    # Built-in mood music is off unless asked for; a music file replaces it.
    if cfg.get("builtin_music") and not cfg.get("music"):
        offset=0.0; spans=[]
        for sc in cfg["scenes"]:
            length=math.ceil(float(sc["duration"])*fps)/fps
            mood=sc.get("mood")
            if mood and mood!="none":
                if spans and spans[-1][0]==mood and abs(spans[-1][2]-offset)<1e-6:
                    spans[-1][2]=offset+length  # keep playing across scenes
                else:
                    spans.append([mood,offset,offset+length])
            offset+=length
        events=[{"name":"music","mood":mood,"at":start,"volume":1.0,
                 "duration":min(end+0.6,offset)-start}  # a short overlap crossfades the moods
                for mood,start,end in spans]+events
    return events

TARGET_LUFS = -14.0   # the usual level for online video
MAX_GAIN_DB = 12.0    # a video with only soft ambience must not be blown up
PEAK_LIMIT = 0.79     # about -2 dBFS, leaving headroom for AAC encoding

def loudness_gain(path):
    """dB needed to bring `path` to TARGET_LUFS; 0 when it is silent or too short to measure."""
    report = subprocess.run(["ffmpeg","-hide_banner","-nostats","-i",str(path),"-af","ebur128=framelog=quiet",
                             "-f","null","-"],capture_output=True,encoding="utf-8",errors="replace",check=True).stderr
    found = re.search(r"I:\s+(-?\d+(?:\.\d+)?) LUFS", report)
    if not found or float(found.group(1)) <= -60:
        return 0.0
    return min(MAX_GAIN_DB, TARGET_LUFS - float(found.group(1)))


def _voice_track_filter(cfg, length):
    base = audio_timeline.ffmpeg_audio_filter("voice", cfg, length)
    enhancement = audio_intelligence.dialogue_filter(cfg)
    return base + ("," + enhancement if enhancement else "")


def _music_track_filter(cfg, length):
    base = audio_timeline.ffmpeg_audio_filter("music", cfg, length)
    scene_gain = audio_intelligence.scene_music_filter(cfg)
    return base + "," + scene_gain


def mux_audio(video, cfg, length, out, effects=None):
    """Add narration and optional looping music that ducks under the voice."""
    voice, music = cfg.get("audio"), cfg.get("music")
    voice_volume = float(cfg.get("voice_volume", 1.0))
    if not 0.0 <= voice_volume <= 2.0:
        raise ValueError("voice_volume must be between 0.0 and 2.0")
    cmd=["ffmpeg","-y","-loglevel","error","-i",str(video)]
    if voice:
        cmd+=["-i",voice]
    if music:
        cmd+=["-stream_loop","-1","-i",music]
        volume=float(cfg.get("music_volume",0.18))
        fade=f"afade=t=out:st={max(0,length-1.5)}:d=1.5"
        if voice:
            graph=(f"[1:a]{_voice_track_filter(cfg, length)},apad,asplit=2[v1][v2];"
                   f"[2:a]{_music_track_filter(cfg, length)},apad[m];[m][v1]{audio_mastering.ducking_filter(cfg)}[duck];"
                   f"[duck][v2]amix=inputs=2:duration=first:normalize=0,{fade}[a]")
        else:
            graph=f"[1:a]{_music_track_filter(cfg, length)},apad,{fade}[a]"
    else:
        graph=f"[1:a]{_voice_track_filter(cfg, length)},apad[a]"
    if effects and voice and not music:  # music and ambience step back while someone speaks
        cmd+=["-i",str(effects)]
        graph=(f"[1:a]{audio_timeline.ffmpeg_audio_filter('voice', cfg, length)},apad,asplit=2[v1][v2];"
               f"[2:a]{audio_mastering.sfx_bus_filter(cfg)},apad[fx];[fx][v1]{audio_mastering.ducking_filter(cfg)}[duck];"
               "[duck][v2]amix=inputs=2:duration=first:normalize=0[a]")
    elif effects:
        index=cmd.count("-i")
        cmd+=["-i",str(effects)]
        head,_,tail=graph.rpartition("[a]")
        graph=(f"{head}[base]{tail};[{index}:a]{audio_mastering.sfx_bus_filter(cfg)},apad[fx];" if voice or music else f"[{index}:a]{audio_mastering.sfx_bus_filter(cfg)},apad[a]")
        if voice or music:
            graph+="[base][fx]amix=inputs=2:duration=first:normalize=0[a]"
    # Audio is padded and cut to the video length, so scenes are never truncated.
    # Mix first, then set the loudness of the finished mix; the balance inside it is unchanged.
    with tempfile.TemporaryDirectory(prefix="mix_") as work:
        mix=Path(work)/"mix.wav"
        subprocess.run(cmd+["-filter_complex",graph,"-map","[a]","-c:a","pcm_f32le",
                            "-t",f"{length:.3f}",str(mix)],check=True)
        level=audio_mastering.mastering_filter(cfg)
        subprocess.run(["ffmpeg","-y","-loglevel","error","-i",str(video),"-i",str(mix),
                        "-map","0:v:0","-map","1:a","-c:v","copy","-af",level,"-c:a","aac","-b:a","192k",
                        "-t",f"{length:.3f}","-movflags","+faststart",str(out)],check=True)

def load_config(src):
    cfg=json.loads(Path(src).read_text(encoding="utf-8")); validate(cfg)
    resolve_paths(cfg,Path(src).resolve().parent)
    for key,label in (("audio","Audio"),("music","Music")):
        if cfg.get(key) and not Path(cfg[key]).is_file():
            raise FileNotFoundError(f"{label} file not found: {cfg[key]}")
    if not features.check("raqm"):
        print("Warning: Pillow has no libraqm; Bangla vowel signs and conjuncts may be misplaced.",file=sys.stderr)
    return cfg

def preview(src,out,columns=4):
    """Contact sheet with a frame from the start, middle and end of every scene."""
    cfg=load_config(src); w,h,_=validate(cfg)
    tw=320; th=round(tw*h/w)
    shots=[(sc,float(sc["duration"])*p) for sc in cfg["scenes"] for p in (0.15,0.5,0.85)]
    columns=3
    sheet=Image.new("RGB",(tw*columns,th*math.ceil(len(shots)/columns)),"black")
    for i,(sc,t) in enumerate(shots):
        thumb=render_frame(cfg,sc,(w,h),t).resize((tw,th),Image.Resampling.LANCZOS)
        sheet.paste(thumb.convert("RGB"),(tw*(i%columns),th*(i//columns)))
    sheet.save(out)

def available_memory_bytes():
    """Best-effort available physical memory without requiring psutil."""
    try:
        return int(os.sysconf("SC_AVPHYS_PAGES") * os.sysconf("SC_PAGE_SIZE"))
    except (AttributeError, OSError, ValueError):
        return None


def worker_count(total_frames, size=None, memory_budget_mb=None):
    """Choose workers within CPU and frame-buffer memory limits.

    RENDER_WORKERS sets the preferred worker count; RENDER_MEMORY_BUDGET_MB
    optionally caps the total memory budget used for in-flight frame buffers.
    """
    wanted=os.environ.get("RENDER_WORKERS","").strip()
    if wanted:
        if not wanted.isdigit() or int(wanted)<1:
            raise ValueError("RENDER_WORKERS must be a positive whole number")
        requested=min(int(wanted),32)
    else:
        requested=1 if total_frames<48 else max(1,min(os.cpu_count() or 1,8))

    if size is None:
        return requested
    width,height=(int(size[0]),int(size[1]))
    if width<1 or height<1:
        raise ValueError("Frame dimensions must be positive")
    configured=os.environ.get("RENDER_MEMORY_BUDGET_MB","").strip()
    if memory_budget_mb is None and configured:
        if not configured.isdigit() or int(configured)<1:
            raise ValueError("RENDER_MEMORY_BUDGET_MB must be a positive whole number")
        memory_budget_mb=int(configured)
    if memory_budget_mb is None:
        available=available_memory_bytes()
        memory_budget_mb=min(512, max(64, int(available*0.35/1048576))) if available else 256
    if int(memory_budget_mb)<1:
        raise ValueError("memory_budget_mb must be positive")
    # Each worker can hold a rendered frame while the parent holds up to
    # three queued results per worker. Reserve four RGBA frames per worker.
    bytes_per_worker=width*height*4*4
    memory_cap=max(1,int(memory_budget_mb)*1048576//bytes_per_worker)
    return max(1,min(requested,memory_cap))


def _temporary_output_path(target):
    """Reserve a unique same-filesystem path for atomic finalization."""
    target=Path(target)
    target.parent.mkdir(parents=True,exist_ok=True)
    fd,name=tempfile.mkstemp(prefix=f".{target.stem}.",suffix=".partial"+target.suffix,
                             dir=str(target.parent))
    os.close(fd)
    Path(name).unlink()
    return Path(name)

_WORKER_JOB=None

def _init_worker(cfg,size):
    global _WORKER_JOB
    _WORKER_JOB=(cfg,size)

def _render_job(index,t,level):
    cfg,size=_WORKER_JOB
    return render_frame(cfg,cfg["scenes"][index],size,t,level).tobytes()

def rendered_frames(cfg,size,jobs,workers):
    """Yield the frame of every (scene index, time, audio level) job, in order."""
    if workers<=1:
        for index,t,level in jobs:
            yield render_frame(cfg,cfg["scenes"][index],size,t,level)
        return
    # spawn everywhere (as on Windows): forked workers would keep FFmpeg's input pipe open
    pool=ProcessPoolExecutor(max_workers=workers,mp_context=multiprocessing.get_context("spawn"),
                             initializer=_init_worker,initargs=(cfg,size))
    try:
        pending=deque()
        for job in jobs:
            pending.append(pool.submit(_render_job,*job))
            if len(pending)>=workers*3:  # bounded so long videos do not fill memory
                yield Image.frombytes("RGBA",size,pending.popleft().result())
        while pending:
            yield Image.frombytes("RGBA",size,pending.popleft().result())
    finally:
        pool.shutdown(wait=True,cancel_futures=True)

def main(src,out):
    cfg=load_config(src); w,h,fps=validate(cfg)
    audio=cfg.get("audio")
    wants_lip_sync = any(
        obj.get("type") == "person" and obj.get("lip_sync")
        for scene in cfg["scenes"] for obj in scene.get("objects", [])
    )
    if wants_lip_sync and not audio:
        raise ValueError("Set top-level 'audio' to use person lip_sync")
    envelope = load_audio_envelope(audio, fps) if wants_lip_sync else []
    frame_index = 0
    events=sound_events(cfg)
    has_audio=bool(audio or cfg.get("music") or events)
    target=Path(out)
    silent=_temporary_output_path(target)
    final_temp=_temporary_output_path(target) if has_audio else silent
    cmd=["ffmpeg","-y","-loglevel","error","-f","rawvideo","-pix_fmt","rgba",
         "-s",f"{w}x{h}","-r",str(fps),"-i","-","-an","-c:v","libx264","-crf","18",
         "-pix_fmt","yuv420p","-movflags","+faststart",str(silent)]
    proc=None
    frames=None
    try:
        proc=subprocess.Popen(cmd,stdin=subprocess.PIPE,stderr=subprocess.PIPE)
        counts=[math.ceil(float(sc["duration"])*fps) for sc in cfg["scenes"]]
        levels=(envelope[i] if i < len(envelope) else 0.0 for i in range(sum(counts)))
        jobs=((n,i/fps,next(levels)) for n,total in enumerate(counts) for i in range(total))
        frames=rendered_frames(cfg,(w,h),jobs,worker_count(sum(counts),(w,h)))
        previous=None
        for sc,total in zip(cfg["scenes"],counts):
            duration=float(sc["duration"])
            transition=sc.get("transition")
            if isinstance(transition,str):
                transition={"type":transition}
            mode=(transition or {}).get("type")
            length=float((transition or {}).get("duration",0.5))
            for i in range(total):
                t=i/fps
                frame=next(frames)
                last=frame
                if mode in TWO_SCENE_TRANSITIONS:
                    if previous is not None and t<length:
                        frame=compose(previous,frame,mode,ease(t/length))
                else:
                    frame=apply_transition(frame,transition,t,duration)
                proc.stdin.write(frame.tobytes())
                frame_index += 1
            previous=last
        frames.close()
        frames=None
        proc.stdin.close()
        return_code=proc.wait()
        detail=(proc.stderr.read() or b"").decode("utf-8","replace").strip()
        if return_code!=0:
            raise RuntimeError("FFmpeg failed while encoding the video"+(f": {detail}" if detail else ""))
        if has_audio:
            effects=None
            try:
                if events:
                    effects=_temporary_output_path(target.with_name(target.stem+"_sfx.wav"))
                    sfx.write_track(effects,events,frame_index/fps)
                mux_audio(silent,cfg,frame_index/fps,final_temp,effects)
            finally:
                if effects:
                    effects.unlink(missing_ok=True)
        os.replace(final_temp,target)
    except Exception:
        if proc is not None and proc.poll() is None:
            try:
                if proc.stdin and not proc.stdin.closed:
                    proc.stdin.close()
            except (BrokenPipeError,OSError):
                pass
            proc.kill()
            proc.wait()
        raise
    finally:
        if frames is not None:
            frames.close()
        if proc is not None and proc.stderr:
            proc.stderr.close()
        if silent != target:
            silent.unlink(missing_ok=True)
        if final_temp != target and final_temp != silent:
            final_temp.unlink(missing_ok=True)

if __name__=="__main__":
    args=sys.argv[1:]
    try:
        if len(args)==3 and args[0]=="--preview":
            preview(args[1],args[2])
        elif len(args)==2:
            main(args[0],args[1])
        else:
            sys.exit("Usage: python render.py [--preview] scene.json output.(mp4|png)")
    except Exception as exc:
        sys.exit(f"Render error: {exc}")
