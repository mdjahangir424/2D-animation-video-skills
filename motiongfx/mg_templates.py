"""Ready-made professional scenes. A scene with "template" expands into ordinary layers."""
from __future__ import annotations


def _text(text, size, y, delay=0.0, anim="slide_up", weight="Regular", **extra):
    layer = {"type": "text", "text": text, "size": size, "y": y, "weight": weight,
             "in": {"type": anim, "delay": delay, "duration": 0.7}}
    layer.update(extra)
    return layer


def _bar(y, delay, w=240, h=12, **extra):
    layer = {"type": "shape", "shape": "rect", "w": w, "h": h, "radius": h / 2, "fill": "accent", "y": y,
             "in": {"type": "stretch", "delay": delay, "duration": 0.6}}
    layer.update(extra)
    return layer


def _heading(scene, portrait):
    if not scene.get("title"):
        return []
    return [_text(scene["title"], 72, "13%" if not portrait else "14%", weight="Bold", max_lines=2),
            _bar("22%" if not portrait else "21%", 0.3, w=160, h=10)]


def intro(scene, cfg, portrait):
    layers = [{"type": "particles", "kind": "dots", "count": 45, "opacity": 0.45}]
    logo = scene.get("logo") or cfg.get("brand", {}).get("logo")
    if logo:
        layers.append({"type": "image", "src": logo, "w": 280, "h": 280, "fit": "contain", "y": "30%",
                       "in": {"type": "pop", "duration": 0.8}})
    layers.append(_text(scene["title"], 128, "52%" if logo else "45%", 0.2, "zoom", "Bold", max_lines=3))
    layers.append(_bar("66%" if logo else "60%", 0.6))
    if scene.get("subtitle"):
        layers.append(_text(scene["subtitle"], 62, "74%" if logo else "69%", 0.8, color="muted"))
    return layers


def title(scene, cfg, portrait):
    layers = [_text(scene["title"], 112, "44%", reveal={"type": "rise_words"}, weight="Bold",
                    anim="fade", max_lines=3), _bar("61%", 0.7)]
    if scene.get("subtitle"):
        layers.append(_text(scene["subtitle"], 60, "70%", 1.0, color="muted"))
    return layers


def bullets(scene, cfg, portrait):
    layers = _heading(scene, portrait)
    items = scene["items"]
    top, span = 32, 58 if len(items) > 3 else 16 * len(items)
    for i, item in enumerate(items):
        y = f"{top + span * (i + 0.5) / len(items)}%"
        delay = 0.5 + i * float(scene.get("step", 0.55))
        layers.append({"type": "shape", "shape": "ellipse", "w": 30, "x": "11%", "y": y, "fill": "accent",
                       "in": {"type": "pop", "delay": delay}})
        layers.append(_text(item, 64, y, delay, "slide_left", x="15%", anchor="left", align="left",
                            max_width="78%", max_lines=2))
    return layers


def stats(scene, cfg, portrait):
    layers = _heading(scene, portrait)
    items = scene["items"]
    for i, item in enumerate(items):
        across = f"{(i + 0.5) * 100 / len(items)}%"
        x, y = ("50%", f"{30 + 62 * (i + 0.5) / len(items)}%") if portrait else (across, "58%")
        delay = 0.3 + i * 0.2
        width = "76%" if portrait else f"{88 / len(items)}%"
        layers.append({"type": "shape", "w": width, "h": f"{52 / len(items)}%" if portrait else "40%",
                       "x": x, "y": y, "radius": 36, "fill": "card", "shadow": True,
                       "in": {"type": "slide_up", "delay": delay}})
        lift = 2.5 if portrait else 5
        base = float(y.rstrip("%"))
        layers.append({"type": "counter", "to": item["value"], "prefix": item.get("prefix", ""),
                       "suffix": item.get("suffix", ""), "decimals": item.get("decimals", 0),
                       "bangla": item.get("bangla", False), "size": 144, "weight": "Bold", "color": "primary",
                       "x": x, "y": f"{base - lift}%", "delay": 0.2, "max_width": width,
                       "start": delay, "in": {"type": "fade"}})
        layers.append(_text(item.get("label", ""), 50, f"{base + lift + 2}%", delay + 0.3, "fade",
                            x=x, color="muted", max_width=width, max_lines=2))
    return layers


def chart(scene, cfg, portrait):
    return _heading(scene, portrait) + [
        {"type": "chart", "chart": scene.get("chart", "bar"), "data": scene["data"],
         "suffix": scene.get("suffix", ""), "decimals": scene.get("decimals", 0),
         "w": "84%" if portrait else "72%", "h": "48%" if portrait else "60%", "y": "58%",
         "size": 42, "in": {"type": "fade", "delay": 0.2}}]


def quote(scene, cfg, portrait):
    layers = [_text("“", 320, "27%", 0.0, "pop", "Bold", color="accent"),
              _text(scene["quote"], 68, "50%", 0.4, "fade", reveal={"type": "words", "step": 0.1},
                    max_width="76%", max_lines=6)]
    if scene.get("author"):
        layers.append(_bar("71%", 1.2, w=90, h=8))
        layers.append(_text(scene["author"], 52, "78%", 1.4, color="muted"))
    return layers


def steps(scene, cfg, portrait):
    """A numbered timeline, across in landscape and downward in portrait."""
    layers = _heading(scene, portrait)
    items = scene["items"]
    n = len(items)
    if portrait:
        layers.append({"type": "shape", "w": 8, "h": f"{60 * (n - 1) / n}%", "x": "16%", "y": "60%",
                       "fill": "muted", "in": {"type": "wipe_down", "delay": 0.4, "duration": 0.5 * n}})
    else:
        layers.append({"type": "shape", "w": f"{84 * (n - 1) / n}%", "h": 8, "y": "52%", "fill": "muted",
                       "in": {"type": "wipe_right", "delay": 0.4, "duration": 0.5 * n}})
    for i, item in enumerate(items):
        delay = 0.4 + i * 0.5
        if portrait:
            x, y = "16%", f"{30 + 60 * (i + 0.5) / n}%"
            label = _text(item, 54, y, delay + 0.2, "slide_left", x="26%", anchor="left", align="left",
                          max_width="66%", max_lines=3)
        else:
            x, y = f"{8 + 84 * (i + 0.5) / n}%", "52%"
            label = _text(item, 48, "68%", delay + 0.2, x=x, max_width=f"{76 / n}%", max_lines=4)
        layers.append({"type": "shape", "shape": "ellipse", "w": 104, "x": x, "y": y, "fill": "primary",
                       "shadow": True, "in": {"type": "pop", "delay": delay}})
        layers.append(_text(str(i + 1), 48, y, delay + 0.1, "pop", "Bold", x=x, color="bg"))
        layers.append(label)
    return layers


def comparison(scene, cfg, portrait):
    layers = _heading(scene, portrait)
    for i, side in enumerate(("left", "right")):
        data = scene[side]
        x, y = ("50%", ("42%", "74%")[i]) if portrait else (("27%", "73%")[i], "60%")
        w, h = ("86%", "28%") if portrait else ("40%", "60%")
        accent = ("muted", "primary")[i]
        group = [{"type": "shape", "w": "100%", "h": "100%", "radius": 36, "fill": "card",
                  "stroke": accent, "stroke_width": 4},
                 _text(data["title"], 64, "15%", 0.2, "fade", "Bold", color=accent, max_width="88%")]
        for k, item in enumerate(data.get("items", [])):
            group.append(_text(item, 48, f"{36 + 56 * k / max(1, len(data['items']))}%", 0.5 + 0.25 * k,
                               "slide_up", max_width="86%", max_lines=2))
        layers.append({"type": "group", "w": w, "h": h, "x": x, "y": y, "layers": group,
                       "in": {"type": "slide_right" if i == 0 else "slide_left", "delay": 0.25 * i}})
    return layers


def lower_third(scene, cfg, portrait):
    y = "76%" if portrait else "80%"
    base = float(y.rstrip("%"))
    return [{"type": "shape", "w": 14, "h": 170, "x": "6%", "y": y, "fill": "accent",
             "in": {"type": "stretch", "duration": 0.3}, "out": "fade"},
            {"type": "text", "text": scene["name"], "size": 60, "weight": "Bold", "x": "8%",
             "y": f"{base - (1.8 if portrait else 3)}%", "anchor": "left", "align": "left", "max_lines": 1,
             "max_width": "80%", "box": {"color": "card", "radius": 12, "padding": 16},
             "in": {"type": "wipe_right", "delay": 0.2}, "out": "wipe_left"},
            {"type": "text", "text": scene.get("role", ""), "size": 36, "x": "8%",
             "y": f"{base + (2.6 if portrait else 5.5)}%", "anchor": "left", "align": "left", "max_lines": 1,
             "max_width": "80%", "color": "bg", "box": {"color": "primary", "radius": 10, "padding": 10},
             "in": {"type": "wipe_right", "delay": 0.45}, "out": "wipe_left"}]


def logo_reveal(scene, cfg, portrait):
    logo = scene.get("logo") or cfg.get("brand", {}).get("logo")
    layers = [{"type": "shape", "shape": "ring", "w": 460, "thickness": 12, "fill": "primary", "y": "43%",
               "keyframes": {"progress": [{"t": 0, "v": 0}, {"t": 1.1, "v": 1}]}}]
    if logo:
        layers.append({"type": "image", "src": logo, "w": 300, "h": 300, "fit": "contain", "y": "43%",
                       "in": {"type": "pop", "delay": 0.5, "duration": 0.8}, "glow": True})
    else:
        layers.append({"type": "shape", "shape": "star", "w": 220, "fill": "accent", "y": "43%", "glow": True,
                       "in": {"type": "spin", "delay": 0.5, "duration": 0.9}})
    if scene.get("title"):
        layers.append(_text(scene["title"], 80, "76%", 1.1, "blur", "Bold"))
    return layers


def outro(scene, cfg, portrait):
    layers = [{"type": "particles", "kind": "confetti", "count": 70},
              _text(scene["title"], 100, "36%", 0.1, "pop", "Bold", max_lines=3)]
    if scene.get("button"):
        layers.append(_text(scene["button"], 56, "58%", 0.7, "pop", "Bold", color="bg",
                            box={"color": "primary", "radius": 60, "padding": 34},
                            loop={"type": "pulse", "speed": 1.6}, shadow=True))
    if scene.get("subtitle"):
        layers.append(_text(scene["subtitle"], 54, "74%", 1.1, color="muted", max_lines=3))
    return layers


def image_focus(scene, cfg, portrait):
    """A full-frame picture or clip with a slow push-in and a headline."""
    kind = "video" if str(scene["src"]).lower().endswith((".mp4", ".mov", ".webm", ".mkv")) else "image"
    layers = [{"type": kind, "src": scene["src"], "w": "100%", "h": "100%",
               "keyframes": {"scale": [{"t": 0, "v": 1.0}, {"t": float(scene.get("duration", 4)), "v": 1.12}]}},
              {"type": "shape", "w": "100%", "h": "40%", "y": "100%", "anchor": "bottom",
               "fill": {"gradient": ["#00000000", "#000000DD"], "angle": 90}}]
    if scene.get("title"):
        layers.append(_text(scene["title"], 76, "80%", 0.3, weight="Bold", color="#FFFFFF", max_lines=2))
    if scene.get("subtitle"):
        layers.append(_text(scene["subtitle"], 40, "90%", 0.6, color="#DDDDDD"))
    return layers


# name: (builder, default seconds, required fields, default background)
TEMPLATES = {
    "intro": (intro, 4, ("title",), {"type": "blobs"}),
    "title": (title, 4, ("title",), {"type": "gradient"}),
    "bullets": (bullets, 6, ("items",), {"type": "grid"}),
    "stats": (stats, 5, ("items",), {"type": "gradient"}),
    "chart": (chart, 5, ("data",), {"type": "gradient"}),
    "quote": (quote, 6, ("quote",), {"type": "blobs"}),
    "steps": (steps, 6, ("items",), {"type": "dots"}),
    "comparison": (comparison, 6, ("left", "right"), {"type": "gradient"}),
    "lower_third": (lower_third, 5, ("name",), {"type": "transparent"}),
    "logo_reveal": (logo_reveal, 4, (), {"type": "rays", "strength": 0.08}),
    "outro": (outro, 5, ("title",), {"type": "blobs"}),
    "image_focus": (image_focus, 5, ("src",), {"type": "solid"}),
}


def expand(scene, cfg):
    name = scene.get("template")
    if not name:
        return scene
    if name not in TEMPLATES:
        raise ValueError(f"unknown template {name!r}; choose from {', '.join(TEMPLATES)}")
    build, seconds, needed, background = TEMPLATES[name]
    missing = [key for key in needed if not scene.get(key)]
    if missing:
        raise ValueError(f"template {name!r} needs: {', '.join(missing)}")
    scene = dict(scene, duration=scene.get("duration", seconds))
    del scene["template"]  # expanded once; loading the result again changes nothing
    scene.setdefault("background", dict(background))
    portrait = cfg.get("format", "16:9") in ("9:16", "4:5")
    scene["layers"] = build(scene, cfg, portrait) + scene.get("layers", [])
    return scene
