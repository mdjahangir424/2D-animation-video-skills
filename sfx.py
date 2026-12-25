"""Sound effects synthesised from scratch, so there are no asset licences to track."""
from __future__ import annotations

import array
import math
import random
import sys
import wave

RATE = 22050
NAMES = ("rain", "thunder", "wind", "birds", "footsteps", "pop", "whoosh", "applause", "water", "cow", "dog", "cat", "goat", "duck")
AMBIENT = ("rain", "wind", "water", "birds")  # these fill whatever length is asked for
LENGTHS = {"thunder": 2.2, "footsteps": 2.0, "pop": 0.15, "whoosh": 0.6, "applause": 2.5,
           "cow": 1.3, "dog": 0.7, "cat": 0.8, "goat": 0.9, "duck": 0.6}


def _noise(n, rng, smooth):
    """Low-passed white noise; smaller `smooth` sounds duller."""
    out, last = [], 0.0
    for _ in range(n):
        last += smooth * (rng.uniform(-1, 1) - last)
        out.append(last)
    return out


def _voice(n, start, end, buzz, wobble=0.0):
    """A pitched animal call gliding from `start` to `end` Hz."""
    out, phase = [], 0.0
    for i in range(n):
        p = i / n
        freq = (start + (end - start) * p) * (1 + wobble * math.sin(i / RATE * math.tau * 9))
        phase += math.tau * freq / RATE
        tone = math.sin(phase) + buzz * (math.sin(2 * phase) / 2 + math.sin(3 * phase) / 3)
        out.append(tone * 0.35 * math.sin(math.pi * min(1.0, p * 1.02)) ** 0.6)
    return out


def synth(name, seconds=None):
    """Return mono samples in -1..1."""
    if name not in NAMES:
        raise ValueError(f"Unknown sound: {name}. Choose one of {', '.join(NAMES)}")
    seconds = float(seconds or LENGTHS.get(name, 3.0))
    n = max(1, int(seconds * RATE))
    rng = random.Random(name)
    if name == "rain":
        out = [x * 0.45 for x in _noise(n, rng, 0.55)]
    elif name == "wind":
        out = [x * (0.9 + 0.6 * math.sin(i / RATE * 1.7)) for i, x in enumerate(_noise(n, rng, 0.04))]
    elif name == "water":
        out = [x * (0.5 + 0.4 * math.sin(i / RATE * 5) * math.sin(i / RATE * 1.3)) for i, x in enumerate(_noise(n, rng, 0.2))]
    elif name == "thunder":
        out = [x * 3.5 * math.exp(-i / RATE * 1.4) * min(1.0, i / 600) for i, x in enumerate(_noise(n, rng, 0.02))]
    elif name == "applause":
        out = [0.0] * n
        for _ in range(int(seconds * 70)):
            at = rng.randrange(n)
            for j, x in enumerate(_noise(220, rng, 0.7)):
                if at + j < n:
                    out[at + j] += x * 0.5 * math.exp(-j / 50)
    elif name == "footsteps":
        out = [0.0] * n
        for k in range(int(seconds / 0.4) + 1):
            at = int(k * 0.4 * RATE)
            for j, x in enumerate(_noise(1400, rng, 0.12)):
                if at + j < n:
                    out[at + j] += x * 2.0 * math.exp(-j / 260)
    elif name == "birds":
        out = [0.0] * n
        at = 0.1
        while at < seconds:
            for k in range(rng.randint(2, 4)):
                start, f = int((at + k * 0.11) * RATE), rng.uniform(2600, 4200)
                for j in range(int(0.07 * RATE)):
                    if start + j < n:
                        p = j / (0.07 * RATE)
                        out[start + j] += 0.18 * math.sin(math.pi * p) * math.sin(math.tau * (f + 900 * p) * j / RATE)
            at += rng.uniform(0.7, 1.5)
    elif name == "pop":
        out = _voice(n, 900, 300, 0.0)
    elif name == "whoosh":
        out = [x * 1.8 * math.sin(math.pi * i / n) ** 2 for i, x in enumerate(_noise(n, rng, 0.18))]
    elif name == "cow":
        out = _voice(n, 165, 120, 0.9, 0.01)
    elif name == "goat":
        out = _voice(n, 420, 380, 0.8, 0.07)
    elif name == "cat":
        out = _voice(n, 750, 480, 0.35, 0.02)
    elif name == "duck":
        out = _voice(n // 2, 520, 380, 1.4) + _voice(n - n // 2, 500, 360, 1.4)
    else:  # dog
        out = _voice(n // 3, 480, 250, 1.1) + [0.0] * (n // 3) + _voice(n - 2 * (n // 3), 500, 260, 1.1)
    if name in AMBIENT:  # soft edges so loops never click
        edge = min(n // 2, int(0.3 * RATE))
        for i in range(edge):
            out[i] *= i / edge
            out[-1 - i] *= i / edge
    return out[:n]


def write_track(path, events, length):
    """Mix [{"at", "name", "duration"?, "volume"?}] into one wav of `length` seconds."""
    mix = [0.0] * max(1, int(length * RATE))
    for event in events:
        start = int(float(event.get("at", 0)) * RATE)
        volume = float(event.get("volume", 0.6))
        for i, x in enumerate(synth(event["name"], event.get("duration"))):
            if 0 <= start + i < len(mix):
                mix[start + i] += x * volume
    samples = array.array("h", (int(max(-1.0, min(1.0, x)) * 32000) for x in mix))
    if sys.byteorder != "little":
        samples.byteswap()
    with wave.open(str(path), "wb") as out:
        out.setnchannels(1)
        out.setsampwidth(2)
        out.setframerate(RATE)
        out.writeframes(samples.tobytes())
