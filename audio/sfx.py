"""Sound effects synthesised from scratch, so there are no asset licences to track."""
from __future__ import annotations

import array
import math
import random
import sys
import wave

import audio_timeline

RATE = 22050
NAMES = ("rain", "thunder", "wind", "birds", "footsteps", "pop", "whoosh", "applause", "water", "cow", "dog", "cat", "goat", "duck", "crickets")
AMBIENT = ("rain", "wind", "water", "birds", "crickets")  # these fill whatever length is asked for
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


def _blip(out, start, freq, length, gain, sweep):
    """Add a short tone that glides by `sweep` (fraction of freq) into `out`."""
    count, phase = max(1, int(length * RATE)), 0.0
    for j in range(count):
        p = j / count
        phase += math.tau * freq * (1 + sweep * p) / RATE
        if 0 <= start + j < len(out):
            out[start + j] += gain * math.sin(math.pi * p) * math.sin(phase)


# Chords (MIDI notes) and the beat length of each mood.
MOODS = {
    "calm": (((60, 64, 67), (57, 60, 64), (65, 69, 72), (67, 71, 74)), 0.52),
    "happy": (((60, 64, 67), (65, 69, 72), (67, 71, 74), (60, 64, 67)), 0.34),
    "sad": (((57, 60, 64), (62, 65, 69), (53, 57, 60), (52, 55, 59)), 0.72),
}


def _note(midi, length, decay, harmonics):
    freq = 440 * 2 ** ((midi - 69) / 12)
    step = math.tau * freq / RATE
    out = []
    for i in range(int(length * RATE)):
        t = i / RATE
        env = min(1.0, t / 0.012) * math.exp(-t * decay) * min(1.0, (length - t) / 0.08)
        out.append(env * sum(g * math.sin(step * i * (k + 1)) for k, g in enumerate(harmonics)))
    return out


def music(mood, seconds):
    """Original background music (plucked melody, soft chords, bass): nothing to license."""
    if mood not in MOODS:
        raise ValueError(f"Unknown music mood: {mood}. Choose one of {', '.join(MOODS)}")
    chords, beat = MOODS[mood]
    n = max(1, int(seconds * RATE))
    out = [0.0] * n
    rng = random.Random(mood)
    cache = {}

    def play(at, midi, length, gain, decay, harmonics):
        key = (midi, length, decay, harmonics)
        if key not in cache:
            cache[key] = _note(midi, length, decay, harmonics)
        start = int(at * RATE)
        for i, x in enumerate(cache[key][:max(0, n - start)]):
            out[start + i] += x * gain

    bar = beat * 4
    pattern = (0, 1, 2, 1, 3, 2, 1, 2)  # 3 is the root an octave up
    for number in range(int(seconds / bar) + 1):
        chord = chords[number % len(chords)]
        at = number * bar
        play(at, chord[0] - 12, bar, 0.11, 0.9, (1.0, 0.25))
        for midi in chord:
            play(at, midi, bar, 0.028, 0.35, (1.0, 0.15))
        for k, step in enumerate(pattern):
            if mood == "sad" and k % 2:
                continue
            midi = (chord[step] if step < 3 else chord[0] + 12) + 12
            play(at + k * beat / 2, midi, beat * 1.6, 0.075 * rng.uniform(0.8, 1.0), 4.0, (1.0, 0.4, 0.15))
    fade = min(n // 2, int(0.8 * RATE))
    for i in range(fade):
        out[i] *= i / fade
        out[-1 - i] *= i / fade
    return out


def synth(name, seconds=None):
    """Return mono samples in -1..1."""
    if name not in NAMES:
        raise ValueError(f"Unknown sound: {name}. Choose one of {', '.join(NAMES)}")
    seconds = float(seconds or LENGTHS.get(name, 3.0))
    n = max(1, int(seconds * RATE))
    rng = random.Random(name)
    if name == "rain":
        out = [x * 0.3 for x in _noise(n, rng, 0.35)]
        for _ in range(int(seconds * 45)):  # separate drops over the hiss
            _blip(out, rng.randrange(n), rng.uniform(1200, 3500), 0.012, rng.uniform(0.03, 0.14), -0.4)
    elif name == "wind":  # two low-pass stages take the hiss out; slow gusts
        last, out = 0.0, []
        for i, x in enumerate(_noise(n, rng, 0.05)):
            last += 0.08 * (x - last)
            out.append(last * (3.2 + 1.8 * math.sin(i / RATE * 0.9) * math.sin(i / RATE * 0.37 + 1)))
    elif name == "water":  # a quiet stream with bubbles
        out = [x * (0.22 + 0.08 * math.sin(i / RATE * 2.1)) for i, x in enumerate(_noise(n, rng, 0.12))]
        for _ in range(int(seconds * 14)):
            _blip(out, rng.randrange(n), rng.uniform(350, 900), rng.uniform(0.03, 0.08), rng.uniform(0.04, 0.11), 0.8)
    elif name == "crickets":
        out = [0.0] * n
        at = 0.1
        while at < seconds:
            for k in range(3):
                _blip(out, int((at + k * 0.045) * RATE), 4300, 0.03, 0.12, 0.0)
            at += rng.uniform(0.35, 0.6)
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
        at = 0.15
        while at < seconds:
            base, sweep = rng.uniform(2200, 3600), rng.choice((-0.25, 0.2, 0.35))
            gain, gap = rng.uniform(0.06, 0.16), rng.uniform(0.09, 0.17)
            for k in range(rng.randint(2, 5)):
                start = int((at + k * gap) * RATE)
                length = rng.uniform(0.05, 0.11)
                _blip(out, start, base * (1 + 0.04 * k), length, gain, sweep)
                _blip(out, start, base * 2 * (1 + 0.04 * k), length, gain * 0.2, sweep)
            at += rng.uniform(0.9, 2.2)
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
        duration = float(event.get("duration") or LENGTHS.get(event.get("name"), 3.0))
        settings = audio_timeline.normalize_sfx_event(event, duration)
        volume = settings["volume"]
        sound = (music(event["mood"], duration) if event["name"] == "music"
                 else synth(event["name"], duration))
        fade_in_samples = int(settings["fade_in"] * RATE)
        fade_out_samples = int(settings["fade_out"] * RATE)
        total = len(sound)
        points = settings["automation"]
        for i, x in enumerate(sound):
            target = start + i
            if 0 <= target < len(mix):
                t = i / RATE
                envelope = 1.0
                if fade_in_samples and i < fade_in_samples:
                    envelope *= i / max(1, fade_in_samples)
                if fade_out_samples and i >= total - fade_out_samples:
                    envelope *= max(0.0, (total - i - 1) / max(1, fade_out_samples))
                envelope *= audio_timeline.gain_at(points, t)
                mix[target] += x * volume * envelope
    peak = max(map(abs, mix))
    scale = 32000 * (0.95 / peak if peak > 0.95 else 1.0)  # quieter as a whole instead of clipping
    samples = array.array("h", (int(x * scale) for x in mix))
    if sys.byteorder != "little":
        samples.byteswap()
    with wave.open(str(path), "wb") as out:
        out.setnchannels(1)
        out.setsampwidth(2)
        out.setframerate(RATE)
        out.writeframes(samples.tobytes())
