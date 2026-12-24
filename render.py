#!/usr/bin/env python3
"""Render a JSON scene file to MP4: render.py scene.json out.mp4"""
import json, math, subprocess, sys
from PIL import Image, ImageDraw, ImageFont

def font(path, size):
    if path:
        return ImageFont.truetype(path, size)
    try:
        return ImageFont.truetype("DejaVuSans-Bold.ttf", size)
    except OSError:
        return ImageFont.load_default(size)

def state(o, t, duration):
    """Object values at time t, eased between the base values and 'to'."""
    start, end = o.get("start", 0), o.get("end", duration)
    p = min(max((t - start) / max(end - start, 1e-6), 0), 1)
    p = p * p * (3 - 2 * p)
    s = dict(o)
    for k, v in o.get("to", {}).items():
        s[k] = o[k] + (v - o[k]) * p
    return s

def draw(img, d, o, t, fpath):
    kind, x, y, color = o["type"], o["x"], o["y"], o.get("color", "#000000")
    if kind == "circle":
        r = o["r"]
        d.ellipse([x - r, y - r, x + r, y + r], fill=color)
    elif kind == "rect":
        w, h = o["w"], o["h"]
        d.rectangle([x - w / 2, y - h / 2, x + w / 2, y + h / 2], fill=color)
    elif kind == "text":
        d.text((x, y), o["text"], font=font(fpath, int(o["size"])), fill=color, anchor="mm")
    elif kind == "person":
        s = o["size"]
        swing = math.sin(t * 8) * s * 0.18 if o.get("walk") else s * 0.12
        lw = max(int(s * 0.05), 2)
        hip, neck, head = y - s * 0.4, y - s * 0.75, s * 0.13
        d.line([x, neck, x, hip], fill=color, width=lw)
        for sign in (-1, 1):
            d.line([x, hip, x + sign * swing, y], fill=color, width=lw)
            d.line([x, neck + s * 0.06, x - sign * swing, hip], fill=color, width=lw)
        d.ellipse([x - head, neck - head * 2, x + head, neck], fill=color)
    elif kind == "image":
        im = Image.open(o["src"]).convert("RGBA").resize((int(o["w"]), int(o["h"])))
        img.paste(im, (int(x - o["w"] / 2), int(y - o["h"] / 2)), im)
    else:
        raise ValueError(f"unknown object type: {kind}")

def main(src, out):
    cfg = json.load(open(src, encoding="utf-8"))
    w, h, fps = cfg.get("width", 1280), cfg.get("height", 720), cfg.get("fps", 24)
    ff = subprocess.Popen(
        ["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24",
         "-s", f"{w}x{h}", "-r", str(fps), "-i", "-", "-c:v", "libx264",
         "-pix_fmt", "yuv420p", out], stdin=subprocess.PIPE)
    for sc in cfg["scenes"]:
        for i in range(int(sc["duration"] * fps)):
            t = i / fps
            img = Image.new("RGB", (w, h), sc.get("background", "#ffffff"))
            d = ImageDraw.Draw(img)
            for o in sc["objects"]:
                draw(img, d, state(o, t, sc["duration"]), t, cfg.get("font"))
            ff.stdin.write(img.tobytes())
    ff.stdin.close()
    if ff.wait():
        sys.exit("ffmpeg failed")

if __name__ == "__main__":
    main(*sys.argv[1:3])
