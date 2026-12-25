"""Weather overlays and time-of-day grading. Deterministic, so frames never flicker."""
from __future__ import annotations

import math
import random
from PIL import Image, ImageChops, ImageDraw

WEATHER = ("rain", "storm", "snow", "leaves", "fog")
TIMES = {"day": (255, 255, 255), "morning": (255, 236, 214), "sunset": (255, 184, 140), "night": (92, 108, 170)}


def time_tint(value, progress):
    """RGB multiplier for "night" or {"from": "day", "to": "night"} at progress 0..1."""
    start, end = (value.get("from", "day"), value.get("to", "day")) if isinstance(value, dict) else (value, value)
    a, b = TIMES[start], TIMES[end]
    p = max(0.0, min(1.0, progress))
    return tuple(round(a[i] + (b[i] - a[i]) * p) for i in range(3))


def darkness(tint):
    """0 in daylight, 1 at full night."""
    return max(0.0, min(1.0, (255 - tint[0]) / (255 - TIMES["night"][0])))


def grade(frame, tint, strength=1.0):
    if tint == (255, 255, 255):
        return frame
    color = tuple(round(255 - (255 - c) * strength) for c in tint)
    return ImageChops.multiply(frame, Image.new("RGBA", frame.size, (*color, 255)))


def draw_weather(frame, kind, t, amount=1.0):
    """Composite `kind` over the frame."""
    if kind not in WEATHER:
        raise ValueError(f"Unsupported weather: {kind}")
    w, h = frame.size
    u = min(w, h)
    layer = Image.new("RGBA", frame.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    rng = random.Random(kind)
    if kind in ("rain", "storm"):
        d.rectangle((0, 0, w, h), fill=(40, 55, 90, 90 if kind == "storm" else 45))
        for _ in range(int(220 * amount)):
            x, y, speed = rng.random() * w * 1.2, rng.random() * h, rng.uniform(1.1, 1.6)
            y = (y + t * h * speed) % (h * 1.1) - h * 0.05
            x = (x - t * h * speed * 0.18) % (w * 1.2) - w * 0.1
            d.line((x, y, x - u * 0.008, y + u * 0.045), fill=(215, 232, 255, 160), width=max(1, int(u * 0.0025)))
        if kind == "storm" and (t % 3.2) < 0.18:
            d.rectangle((0, 0, w, h), fill=(235, 240, 255, int(170 * (1 - (t % 3.2) / 0.18))))
    elif kind in ("snow", "leaves"):
        for _ in range(int((130 if kind == "snow" else 35) * amount)):
            x, y, speed, phase = rng.random() * w, rng.random() * h, rng.uniform(0.08, 0.18), rng.random() * math.tau
            y = (y + t * h * speed) % (h * 1.05) - h * 0.02
            x = (x + math.sin(t * 1.5 + phase) * u * 0.03) % w
            r = u * rng.uniform(0.003, 0.007)
            if kind == "snow":
                d.ellipse((x - r, y - r, x + r, y + r), fill=(255, 255, 255, 220))
            else:
                a = t * 3 + phase
                dx, dy = math.cos(a) * r * 2.6, math.sin(a) * r * 2.6
                color = rng.choice(((214, 120, 46), (190, 160, 50), (160, 82, 45)))
                d.polygon([(x - dx, y - dy), (x + dy * 0.5, y - dx * 0.5), (x + dx, y + dy), (x - dy * 0.5, y + dx * 0.5)],
                          fill=(*color, 235))
    else:  # fog: soft drifting bands
        small = Image.new("RGBA", (w // 8, h // 8), (0, 0, 0, 0))
        sd = ImageDraw.Draw(small)
        for i in range(9):
            cx = (rng.random() * w + t * (10 + i * 3)) % (w * 1.4) - w * 0.2
            cy = h * rng.uniform(0.45, 0.95)
            sd.ellipse(((cx - w * 0.25) / 8, (cy - h * 0.07) / 8, (cx + w * 0.25) / 8, (cy + h * 0.07) / 8),
                       fill=(235, 240, 245, int(95 * amount)))
        layer = small.resize(frame.size, Image.Resampling.BICUBIC)
    frame.alpha_composite(layer)
