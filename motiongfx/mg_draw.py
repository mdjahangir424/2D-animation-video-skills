"""Draw one layer's content as a tight RGBA tile. Movement is applied later by the engine."""
from __future__ import annotations

import math
import random
from functools import lru_cache
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw, ImageOps

from mg_core import color, ease, length
from render import load_font

SS = 2  # supersampling for smooth shape edges
TEXT_UNITS = ("typewriter", "words", "lines", "rise_words")


@lru_cache(maxsize=256)
def font_for(path, size, weight):
    return load_font(path, size, weight)


def gradient(size, colors, angle=0.0):
    """Linear gradient through `colors` (RGBA); 0 degrees runs left to right."""
    w, h = max(1, size[0]), max(1, size[1])
    strip = Image.new("RGBA", (256, 1))
    spans = max(1, len(colors) - 1)
    for x in range(256):
        p = x / 255 * spans
        i = min(int(p), spans - 1)
        a, b = colors[i], colors[min(i + 1, len(colors) - 1)]
        f = p - i
        strip.putpixel((x, 0), tuple(round(a[c] + (b[c] - a[c]) * f) for c in range(4)))
    if angle % 360 == 0:
        return strip.resize((w, h), Image.Resampling.BILINEAR)
    side = int(math.hypot(w, h)) + 2
    big = strip.resize((side, side), Image.Resampling.BILINEAR).rotate(-angle, Image.Resampling.BILINEAR)
    left, top = (side - w) // 2, (side - h) // 2
    return big.crop((left, top, left + w, top + h))


def filled(mask, fill, theme):
    """Paint `mask` with a colour or a {"gradient": [...], "angle": deg} fill."""
    if isinstance(fill, dict):
        tile = gradient(mask.size, [color(c, theme) for c in fill["gradient"]], fill.get("angle", 0))
    else:
        tile = Image.new("RGBA", mask.size, color(fill, theme))
    tile.putalpha(ImageChops.multiply(tile.getchannel("A"), mask))
    return tile


# ---------------------------------------------------------------- shapes
def shape_tile(layer, env, t):
    theme, unit = env["theme"], env["unit"]
    kind = layer.get("shape", "rect")
    w = max(1, round(length(layer.get("w", 200), env["w"], unit)))
    h = max(1, round(length(layer.get("h", layer.get("w", 200)), env["h"], unit)))
    stroke = round(float(layer.get("stroke_width", 0)) * unit)
    if kind == "line":
        h = max(1, round(float(layer.get("h", 8)) * unit))
    pad = stroke + 2
    size = ((w + 2 * pad) * SS, (h + 2 * pad) * SS)
    box = [pad * SS, pad * SS, (pad + w) * SS - 1, (pad + h) * SS - 1]

    def paint(draw, outline):
        args = {"outline": 255, "width": max(1, stroke * SS)} if outline else {"fill": 255}
        if kind in ("rect", "line"):
            radius = float(layer.get("radius", 0 if kind == "rect" else 99)) * unit * SS
            radius = max(0, min(radius, (box[2] - box[0]) / 2, (box[3] - box[1]) / 2))
            draw.rounded_rectangle(box, radius=radius, **args)
        elif kind == "ellipse":
            draw.ellipse(box, **args)
        elif kind == "ring":
            sweep = 360 * float(layer.get("progress", 1))
            thick = max(1, round(float(layer.get("thickness", 24)) * unit * SS))
            if sweep > 0:
                draw.arc(box, -90, -90 + sweep, fill=255, width=thick)
        elif kind in ("polygon", "star"):
            count = int(layer.get("points", 5 if kind == "star" else 3))
            corners = count * (2 if kind == "star" else 1)
            cx, cy = size[0] / 2, size[1] / 2
            points = []
            for i in range(corners):
                r = 1.0 if kind == "polygon" or i % 2 == 0 else float(layer.get("inner", 0.45))
                a = -math.pi / 2 + i * math.tau / corners
                points.append((cx + math.cos(a) * r * w * SS / 2, cy + math.sin(a) * r * h * SS / 2))
            draw.polygon(points, **args)
        elif kind == "path":  # points as fractions of the box
            points = [(box[0] + x * w * SS, box[1] + y * h * SS) for x, y in layer["path"]]
            if outline or layer.get("closed") is False:
                shown = max(2, math.ceil(len(points) * float(layer.get("progress", 1))))
                draw.line(points[:shown], fill=255, width=max(1, stroke * SS or 6 * SS), joint="curve")
            else:
                draw.polygon(points, **args)
        else:
            raise ValueError(f"unknown shape {kind!r}")

    tile = Image.new("RGBA", size, (0, 0, 0, 0))
    open_path = kind == "path" and layer.get("closed") is False
    if layer.get("fill", "primary") not in (None, "none"):
        mask = Image.new("L", size, 0)
        paint(ImageDraw.Draw(mask), False)
        tile.alpha_composite(filled(mask, layer.get("fill", "primary"), theme))
    if stroke and not open_path:
        mask = Image.new("L", size, 0)
        paint(ImageDraw.Draw(mask), True)
        tile.alpha_composite(filled(mask, layer.get("stroke", "accent"), theme))
    return tile.resize((w + 2 * pad, h + 2 * pad), Image.Resampling.LANCZOS)


# ---------------------------------------------------------------- text
def wrap(text, font, max_width):
    lines = []
    for paragraph in str(text).split("\n"):
        line = ""
        for word in paragraph.split():
            test = f"{line} {word}".strip()
            if line and font.getlength(test) > max_width:
                lines.append(line)
                line = word
            else:
                line = test
        lines.append(line)
    return lines


def layout_text(layer, env, text):
    """Font and wrapped lines, shrunk until they fit the width and `max_lines`."""
    unit = env["unit"]
    size = max(8, round(float(layer.get("size", 64)) * unit))
    max_width = length(layer.get("max_width", "86%"), env["w"], unit)
    max_lines = int(layer.get("max_lines", 4))
    path = layer.get("font") or env.get("font")
    while True:
        font = font_for(path, size, layer.get("weight", "Regular"))
        lines = wrap(text, font, max_width)
        widest = max(font.getlength(line) for line in lines)
        if size <= 10 or (len(lines) <= max_lines and widest <= max_width):
            return font, size, lines
        size = max(10, int(size * 0.92))


def text_tile(layer, env, t):
    """Text with fill, outline and highlight box; `reveal` animates it unit by unit.

    Characters are revealed by re-rendering a longer prefix, never by splitting
    glyphs, so Bangla conjuncts and vowel signs keep their shapes.
    """
    theme, unit = env["theme"], env["unit"]
    full = str(layer.get("text", ""))
    font, size, lines = layout_text(layer, env, full)
    reveal = layer.get("reveal")
    if isinstance(reveal, str):
        reveal = {"type": reveal}
    stroke = round(float(layer.get("stroke_width", 0)) * unit)
    box = layer.get("box")
    pad = round(float((box or {}).get("padding", 24)) * unit) if box else 0
    pad += stroke + round(size * 0.25)
    ascent, descent = font.getmetrics()
    line_height = round((ascent + descent) * float(layer.get("line_spacing", 1.05)))
    widths = [font.getlength(line) for line in lines]
    width = math.ceil(max(widths)) + 2 * pad
    height = line_height * len(lines) + 2 * pad
    align = layer.get("align", "center")
    mask = Image.new("L", (width, height), 0)
    stroke_mask = Image.new("L", (width, height), 0)

    units = 0
    if reveal:
        kind = reveal.get("type", "words")
        if kind not in TEXT_UNITS:
            raise ValueError(f"unknown reveal {kind!r}; choose from {', '.join(TEXT_UNITS)}")
        start = float(reveal.get("delay", 0.0))
        counts = [1 if kind == "lines" else len(line) if kind == "typewriter" else len(line.split()) for line in lines]
        units = sum(counts)
        step = float(reveal.get("step", 0.045 if kind == "typewriter" else 0.12 if kind != "lines" else 0.25))
        fade = float(reveal.get("duration", 0.35))

    def put(x, y, piece, amount, rise):
        if amount <= 0:
            return
        level = round(255 * min(1.0, amount))
        pos = (x, y + rise)
        if stroke:
            ImageDraw.Draw(stroke_mask).text(pos, piece, font=font, fill=level, stroke_width=stroke, stroke_fill=level)
        ImageDraw.Draw(mask).text(pos, piece, font=font, fill=level)

    index = 0
    for row, (line, wide) in enumerate(zip(lines, widths)):
        x = pad if align == "left" else width - pad - wide if align == "right" else (width - wide) / 2
        y = pad + row * line_height
        if not reveal:
            put(x, y, line, 1, 0)
        elif kind == "typewriter":
            shown = max(0, min(len(line), int((t - start) / step) - index + 1)) if t >= start else 0
            if shown:
                put(x, y, line[:shown], 1, 0)
            index += len(line)
        elif kind == "lines":
            p = ease((t - start - index * step) / fade, "out")
            put(x, y, line, p, round((1 - p) * size * 0.5))
            index += 1
        else:
            words = line.split()
            for n, word in enumerate(words):
                raw = (t - start - index * step) / fade
                p = ease(raw, "out")
                offset = font.getlength(" ".join(words[:n]) + " ") if n else 0
                rise = round((1 - ease(raw, "back_out")) * size * 0.6) if kind == "rise_words" else 0
                put(x + offset, y, word, p, rise)
                index += 1

    tile = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    if box:
        back = Image.new("L", (width, height), 0)
        inset = stroke + round(size * 0.25)
        ImageDraw.Draw(back).rounded_rectangle([inset, inset, width - inset - 1, height - inset - 1],
                                               radius=float(box.get("radius", 24)) * unit, fill=255)
        tile.alpha_composite(filled(back, box.get("color", "card"), theme))
    if stroke:
        tile.alpha_composite(filled(stroke_mask, layer.get("stroke", "bg"), theme))
    tile.alpha_composite(filled(mask, layer.get("color", "text"), theme))
    return tile


def counter_tile(layer, env, t):
    """A number that counts from `from` to `to`."""
    p = ease((t - float(layer.get("delay", 0))) / float(layer.get("duration", 1.6)), layer.get("ease", "out"))
    a, b = float(layer.get("from", 0)), float(layer["to"])
    digits = int(layer.get("decimals", 0))
    number = f"{a + (b - a) * p:,.{digits}f}"
    if layer.get("bangla"):
        number = number.translate(str.maketrans("0123456789", "০১২৩৪৫৬৭৮৯"))
    text = f"{layer.get('prefix', '')}{number}{layer.get('suffix', '')}"
    return text_tile(dict(layer, text=text, reveal=None, max_lines=1), env, t)


# ---------------------------------------------------------------- images and footage
@lru_cache(maxsize=32)
def open_image(path):
    with Image.open(path) as source:
        return ImageOps.exif_transpose(source).convert("RGBA")


def fit_image(picture, layer, env):
    unit = env["unit"]
    w = length(layer["w"], env["w"], unit) if "w" in layer else None
    h = length(layer["h"], env["h"], unit) if "h" in layer else None
    if w is None and h is None:
        w = picture.width * unit
    if w is None:
        w = picture.width * h / picture.height
    if h is None:
        h = picture.height * w / picture.width
    size = (max(1, round(w)), max(1, round(h)))
    mode = layer.get("fit", "cover")
    if mode == "contain":
        out = ImageOps.contain(picture, size, Image.Resampling.LANCZOS)
    elif mode == "stretch":
        out = picture.resize(size, Image.Resampling.LANCZOS)
    else:
        out = ImageOps.fit(picture, size, Image.Resampling.LANCZOS)
    radius = float(layer.get("radius", 0)) * unit
    if radius:
        mask = Image.new("L", out.size, 0)
        ImageDraw.Draw(mask).rounded_rectangle([0, 0, out.width - 1, out.height - 1], radius=radius, fill=255)
        out.putalpha(ImageChops.multiply(out.getchannel("A"), mask))
    return out


def image_tile(layer, env, t):
    return fit_image(open_image(layer["src"]), layer, env)


def video_tile(layer, env, t):
    frames = sorted(Path(layer["_frames"]).glob("*.jpg"))
    if not frames:
        raise ValueError(f"no frames could be read from {layer['src']}")
    index = int(max(0.0, t) * env["fps"])
    index = index % len(frames) if layer.get("loop_video") else min(index, len(frames) - 1)
    with Image.open(frames[index]) as frame:
        return fit_image(frame.convert("RGBA"), layer, env)


# ---------------------------------------------------------------- charts
def chart_tile(layer, env, t):
    theme, unit = env["theme"], env["unit"]
    kind = layer.get("chart", "bar")
    data = layer["data"]
    values = [float(d["value"]) for d in data]
    w = max(10, round(length(layer.get("w", "70%"), env["w"], unit)))
    h = max(10, round(length(layer.get("h", "50%"), env["h"], unit)))
    p = ease((t - float(layer.get("delay", 0.2))) / float(layer.get("duration", 1.4)), "out")
    tile = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    draw = ImageDraw.Draw(tile)
    size = max(10, round(float(layer.get("size", 32)) * unit))
    font = font_for(layer.get("font") or env.get("font"), size, "Regular")
    ink, muted = color("text", theme), color("muted", theme)
    palette = layer.get("colors", ["primary", "accent", "muted", "text"])
    suffix = str(layer.get("suffix", ""))

    def shade(i):
        return color(data[i].get("color", palette[i % len(palette)]), theme)

    def number(v):
        return f"{v:,.{int(layer.get('decimals', 0))}f}{suffix}"

    top, bottom = size * 2, h - size * 2
    high = max(max(values), 0) or 1
    if kind == "bar":
        slot = w / len(data)
        for i, item in enumerate(data):
            grow = ease(p * 1.4 - 0.4 * i / max(1, len(data) - 1), "out")
            y = bottom - (bottom - top) * max(0, values[i]) / high * grow
            draw.rounded_rectangle([slot * i + slot * 0.2, min(y, bottom - 2), slot * (i + 1) - slot * 0.2, bottom],
                                   radius=min(14 * unit, slot * 0.1), fill=shade(i))
            draw.text((slot * (i + 0.5), y - 8 * unit), number(values[i] * grow), font=font, fill=ink, anchor="ms")
            draw.text((slot * (i + 0.5), bottom + size), str(item.get("label", "")), font=font, fill=muted, anchor="mm")
    elif kind == "line":
        margin = size * 1.5
        step = (w - 2 * margin) / max(1, len(data) - 1)
        points = [(margin + i * step, bottom - (bottom - top) * max(0, v) / high) for i, v in enumerate(values)]
        reach = p * (len(points) - 1)
        path = points[:int(reach) + 1]
        if reach < len(points) - 1:
            a, b = points[int(reach)], points[int(reach) + 1]
            f = reach - int(reach)
            path.append((a[0] + (b[0] - a[0]) * f, a[1] + (b[1] - a[1]) * f))
        draw.line([(margin, bottom), (w - margin, bottom)], fill=muted, width=max(1, round(2 * unit)))
        if len(path) > 1:
            draw.line(path, fill=color("primary", theme), width=max(2, round(8 * unit)), joint="curve")
        r = 10 * unit
        for i, (x, y) in enumerate(points):
            if i <= reach:
                draw.ellipse([x - r, y - r, x + r, y + r], fill=color("accent", theme))
                draw.text((x, y - 2 * r), number(values[i]), font=font, fill=ink, anchor="ms")
                draw.text((x, bottom + size), str(data[i].get("label", "")), font=font, fill=muted, anchor="mm")
    elif kind in ("pie", "donut"):
        side = min(h, w // 2 if w > h else w)
        total = sum(max(0, v) for v in values) or 1
        big = Image.new("RGBA", (side * SS, side * SS), (0, 0, 0, 0))
        pen = ImageDraw.Draw(big)
        angle = -90.0
        for i, v in enumerate(values):
            sweep = 360 * max(0, v) / total * p
            if sweep > 0:
                pen.pieslice([0, 0, side * SS - 1, side * SS - 1], angle, angle + sweep, fill=shade(i))
            angle += sweep
        if kind == "donut":
            hole = side * SS * 0.28
            pen.ellipse([hole, hole, side * SS - hole, side * SS - hole], fill=(0, 0, 0, 0))
        tile.alpha_composite(big.resize((side, side), Image.Resampling.LANCZOS), (0, (h - side) // 2))
        row = size * 1.7
        y = (h - row * len(data)) / 2 + row / 2
        for i, item in enumerate(data):
            draw.ellipse([side + size, y - size * 0.35, side + size * 1.7, y + size * 0.35], fill=shade(i))
            draw.text((side + size * 2.2, y), f"{item.get('label', '')}  {number(values[i])}",
                      font=font, fill=ink, anchor="lm")
            y += row
    else:
        raise ValueError(f"unknown chart {kind!r}; choose from bar, line, pie, donut")
    return tile


def particles_tile(layer, env, t):
    """Confetti, snow, sparkles or rising dots over the whole frame; repeatable by seed."""
    theme, unit = env["theme"], env["unit"]
    kind = layer.get("kind", "dots")
    if kind not in ("dots", "confetti", "sparkle", "snow"):
        raise ValueError(f"unknown particles {kind!r}")
    w, h = env["w"], env["h"]
    rng = random.Random(layer.get("seed", 7))
    tile = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    draw = ImageDraw.Draw(tile)
    palette = layer.get("colors", ["primary", "accent", "text"])
    for i in range(int(layer.get("count", 60))):
        x, y = rng.random() * w, rng.random() * h
        speed, size, phase = rng.uniform(0.5, 1.5), rng.uniform(3, 10) * unit, rng.random() * math.tau
        fill = color(palette[i % len(palette)], theme)
        if kind == "confetti":
            y = (y + t * speed * 260 * unit) % h
            x += math.sin(t * 2 + phase) * 30 * unit
            a = t * 4 * speed + phase
            dx, dy = math.cos(a) * size * 1.6, math.sin(a) * size * 1.6
            draw.line([(x - dx, y - dy), (x + dx, y + dy)], fill=fill, width=max(1, round(size)))
            continue
        if kind == "snow":
            y = (y + t * speed * 90 * unit) % h
            x += math.sin(t + phase) * 25 * unit
        else:
            y = (y - t * speed * 40 * unit) % h
        if kind == "sparkle":
            r = size * 1.8 * abs(math.sin(t * 3 * speed + phase))
            draw.polygon([(x, y - r), (x + r * 0.2, y), (x, y + r), (x - r * 0.2, y)], fill=fill)
            draw.polygon([(x - r, y), (x, y - r * 0.2), (x + r, y), (x, y + r * 0.2)], fill=fill)
        else:
            draw.ellipse([x - size / 2, y - size / 2, x + size / 2, y + size / 2], fill=fill)
    return tile


DRAWERS = {"shape": shape_tile, "text": text_tile, "counter": counter_tile, "image": image_tile,
           "video": video_tile, "chart": chart_tile, "particles": particles_tile}
