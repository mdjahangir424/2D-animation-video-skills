"""Shared basics for the motion-graphics engine: easing, colours, themes, keyframes."""
from __future__ import annotations

import math

from PIL import ImageColor


def _cubic_out(p):
    return 1 - (1 - p) ** 3


def _bounce_out(p):
    n, d = 7.5625, 2.75
    if p < 1 / d:
        return n * p * p
    if p < 2 / d:
        p -= 1.5 / d
        return n * p * p + 0.75
    if p < 2.5 / d:
        p -= 2.25 / d
        return n * p * p + 0.9375
    p -= 2.625 / d
    return n * p * p + 0.984375


EASINGS = {
    "linear": lambda p: p,
    "in": lambda p: p ** 3,
    "out": _cubic_out,
    "in_out": lambda p: 4 * p ** 3 if p < 0.5 else 1 - (-2 * p + 2) ** 3 / 2,
    "expo_out": lambda p: 1.0 if p >= 1 else 1 - 2 ** (-10 * p),
    "back_out": lambda p: 1 + 2.70158 * (p - 1) ** 3 + 1.70158 * (p - 1) ** 2,
    "back_in": lambda p: 2.70158 * p ** 3 - 1.70158 * p ** 2,
    "elastic_out": lambda p: p if p in (0.0, 1.0) else 2 ** (-10 * p) * math.sin((p * 10 - 0.75) * math.tau / 3) + 1,
    "bounce_out": _bounce_out,
    "spring": lambda p: 1.0 if p >= 1 else 1 - math.exp(-6 * p) * math.cos(12 * p),
    "hold": lambda p: 0.0 if p < 1 else 1.0,
}


def cubic_bezier(x1, y1, x2, y2, p):
    """CSS-style timing curve."""
    def curve(t, a, b):
        return 3 * (1 - t) ** 2 * t * a + 3 * (1 - t) * t ** 2 * b + t ** 3
    low, high = 0.0, 1.0
    for _ in range(30):
        mid = (low + high) / 2
        if curve(mid, x1, x2) < p:
            low = mid
        else:
            high = mid
    return curve((low + high) / 2, y1, y2)


def ease(p, mode="out"):
    """Ease 0..1. `mode` is a name from EASINGS or a [x1, y1, x2, y2] bezier."""
    p = max(0.0, min(1.0, p))
    if isinstance(mode, (list, tuple)):
        if p in (0.0, 1.0):
            return p
        return cubic_bezier(*[float(v) for v in mode], p)
    if mode not in EASINGS:
        raise ValueError(f"unknown easing {mode!r}; choose from {', '.join(EASINGS)}")
    return EASINGS[mode](p)


THEMES = {
    "midnight": {"bg": "#0B1020", "bg2": "#1D2A5B", "text": "#F5F7FF", "muted": "#A8B3D6",
                 "primary": "#5B8CFF", "accent": "#FFB547", "card": "#18213F"},
    "clean": {"bg": "#F7F8FC", "bg2": "#E4E9F7", "text": "#141A2E", "muted": "#5A6485",
              "primary": "#3557E0", "accent": "#F2683C", "card": "#FFFFFF"},
    "sunset": {"bg": "#2A0E3F", "bg2": "#A8325A", "text": "#FFF4EC", "muted": "#F0C4C4",
               "primary": "#FF7A59", "accent": "#FFD166", "card": "#471A52"},
    "lime": {"bg": "#0C0F0A", "bg2": "#17240F", "text": "#F4FFE9", "muted": "#AFC39B",
             "primary": "#B6F23C", "accent": "#FFFFFF", "card": "#1B2613"},
    "forest": {"bg": "#062B25", "bg2": "#0F5A48", "text": "#F1FFF9", "muted": "#AAD9C8",
               "primary": "#34D399", "accent": "#FBBF24", "card": "#0D4035"},
}


def theme_of(cfg):
    """The project's theme with any brand colours laid over it."""
    name = cfg.get("theme", "midnight")
    if name not in THEMES:
        raise ValueError(f"unknown theme {name!r}; choose from {', '.join(THEMES)}")
    theme = dict(THEMES[name])
    theme.update(cfg.get("brand", {}).get("colors", {}))
    return theme


def color(value, theme, opacity=1.0):
    """RGBA from a CSS colour or a theme key such as "primary"."""
    value = theme.get(value, value)
    rgba = ImageColor.getcolor(value, "RGBA")
    return (*rgba[:3], max(0, min(255, round(rgba[3] * opacity))))


def length(value, total, unit):
    """A design-pixel number (short side = 1080) or a "50%" share of `total`."""
    if isinstance(value, str) and value.strip().endswith("%"):
        return float(value.strip()[:-1]) * total / 100
    return float(value) * unit


def keyframed(frames, t):
    """Value at time `t` of [{"t", "v", "ease"}]; "ease" shapes the move into that key."""
    frames = sorted(frames, key=lambda f: f["t"])
    if t <= frames[0]["t"]:
        return frames[0]["v"]
    for before, after in zip(frames, frames[1:]):
        if t < after["t"]:
            p = ease((t - before["t"]) / (after["t"] - before["t"]), after.get("ease", "in_out"))
            a, b = before["v"], after["v"]
            if isinstance(a, str) or isinstance(b, str):  # percentages
                unit = "%" if str(a).endswith("%") else ""
                value = float(str(a).rstrip("%")) * (1 - p) + float(str(b).rstrip("%")) * p
                return f"{value}{unit}" if unit else value
            return a + (b - a) * p
    return frames[-1]["v"]
