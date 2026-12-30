"""Sound effects synthesised from scratch, so there are no asset licences to track."""
from __future__ import annotations

import array
import math
import random
import sys
import wave

import audio_timeline

RATE = 22050
NAMES = ("rain", "thunder", "wind", "birds", "footsteps", "pop", "whoosh", "applause", "water", "cow", "dog", "cat", "goat", "duck", "crickets",
         "leaves", "frogs", "crowd", "traffic", "rooster", "hen", "chick", "owl", "splash", "bell", "step")
AMBIENT = ("rain", "wind", "water", "birds", "crickets", "leaves", "frogs", "crowd", "traffic")  # these fill whatever length is asked for
LENGTHS = {"thunder": 2.2, "footsteps": 2.0, "pop": 0.15, "whoosh": 0.6, "applause": 2.5,
           "cow": 1.3, "dog": 0.7, "cat": 0.8, "goat": 0.9, "duck": 0.7,
           "rooster": 1.7, "hen": 1.1, "chick": 0.9, "owl": 1.6, "splash": 0.8, "bell": 1.8, "step": 0.16}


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


def _resonate(samples, freq, width):
    """A two-pole resonator: the colour a throat or beak gives to a raw buzz."""
    r = math.exp(-math.pi * width / RATE)
    a, b = 2 * r * math.cos(math.tau * freq / RATE), -r * r
    y1 = y2 = 0.0
    out = []
    for x in samples:
        y = x + a * y1 + b * y2
        out.append(y)
        y2, y1 = y1, y
    return out


def _call(seconds, pitch, formants, rng, breath=0.05, tremor=0.0, attack=0.04, release=0.12):
    """A voiced animal call. `pitch` is [(position 0..1, Hz), ...]."""
    n = max(1, int(seconds * RATE))
    phase, raw = 0.0, []
    for i in range(n):
        p = i / n
        for (x0, f0), (x1, f1) in zip(pitch, pitch[1:]):
            if x0 <= p <= x1:
                freq = f0 + (f1 - f0) * (p - x0) / (x1 - x0 or 1)
                break
        else:
            freq = pitch[-1][1]
        freq *= 1 + 0.015 * math.sin(i / RATE * 31) + tremor * math.sin(i / RATE * math.tau * 8)
        phase = (phase + freq / RATE) % 1.0
        envelope = min(1.0, p * seconds / attack, (1 - p) * seconds / release)
        raw.append((1 - 2 * phase + breath * rng.uniform(-1, 1)) * max(0.0, envelope))
    out = [0.0] * n
    for freq, width, gain in formants:
        band = _resonate(raw, freq, width)
        peak = max(map(abs, band)) or 1.0
        for i, x in enumerate(band):
            out[i] += x / peak * gain
    peak = max(map(abs, out)) or 1.0
    return [x / peak * 0.6 for x in out]


def _animal(name, seconds, rng):
    """Calls built from a voice source plus resonances; `seconds` sets the overall length."""
    def rest(length):
        return [0.0] * max(0, int(length * RATE))

    s = seconds
    if name == "cow":  # "mmm-ooo" opening then closing
        return _call(s, [(0, 95), (0.25, 135), (0.7, 128), (1, 92)], [(330, 90, 1.0), (680, 130, 0.6), (2300, 300, 0.08)],
                     rng, 0.04, 0.004, 0.18, 0.35)
    if name == "goat":
        return _call(s, [(0, 330), (0.2, 390), (1, 340)], [(700, 160, 1.0), (1500, 220, 0.7), (2600, 300, 0.25)],
                     rng, 0.08, 0.07, 0.05, 0.2)
    if name == "cat":
        return _call(s, [(0, 500), (0.35, 760), (1, 460)], [(900, 250, 1.0), (1900, 300, 0.6), (3200, 400, 0.15)],
                     rng, 0.03, 0.01, 0.09, 0.25)
    if name == "dog":
        bark = lambda: _call(s * 0.24, [(0, 290), (0.2, 470), (1, 220)], [(620, 200, 1.0), (1350, 300, 0.7), (2500, 500, 0.3)],
                             rng, 0.45, 0.0, 0.012, 0.09)
        return bark() + rest(s * 0.16) + bark() + rest(s * 0.36)
    if name == "duck":
        quack = lambda f: _call(s * 0.3, [(0, f * 0.9), (0.2, f), (1, f * 0.72)], [(1000, 120, 1.0), (1550, 160, 0.8), (2900, 300, 0.3)],
                                rng, 0.12, 0.0, 0.02, 0.1)
        return quack(330) + rest(s * 0.08) + quack(310) + rest(s * 0.32)
    if name == "rooster":  # cock-a-doodle-doo: two short notes, a long held one, a falling tail
        note = lambda length, a, b: _call(s * length, [(0, a), (0.3, b), (1, b * 0.92)],
                                          [(1100, 220, 1.0), (2100, 260, 0.8), (3300, 400, 0.3)], rng, 0.08, 0.012, 0.02, 0.05)
        return note(0.11, 420, 560) + rest(s * 0.04) + note(0.1, 500, 640) + rest(s * 0.03) + note(0.2, 650, 860) + _call(
            s * 0.52, [(0, 820), (0.6, 780), (1, 430)], [(1100, 220, 1.0), (2100, 260, 0.8), (3300, 400, 0.3)],
            rng, 0.1, 0.02, 0.02, 0.2)
    if name == "hen":  # clucks
        out = []
        for k, length in enumerate((0.09, 0.08, 0.09, 0.22)):
            out += _call(s * length, [(0, 330), (0.5, 430 + 40 * k), (1, 300)], [(850, 180, 1.0), (1900, 300, 0.5)],
                         rng, 0.2, 0.0, 0.01, 0.04) + rest(s * 0.12)
        return out
    out = rest(s)  # chick peeps
    for k in range(5):
        _blip(out, int(k * s / 5.2 * RATE), 3300 + rng.uniform(-200, 300), 0.07, 0.28, 0.25)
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
        out, low = [], 0.0
        for i in range(n):  # the filter opens as the swish passes, then closes
            sweep = math.sin(math.pi * i / n)
            low += (0.04 + 0.4 * sweep ** 2) * (rng.uniform(-1, 1) - low)
            out.append(low * 1.7 * sweep ** 1.5)
    elif name in ("cow", "goat", "cat", "dog", "duck", "rooster", "hen", "chick"):
        out = _animal(name, seconds, rng)
    elif name == "leaves":  # dry rustle that rises and falls with the breeze
        raw = _noise(n, rng, 0.75)
        smooth = _noise(n, random.Random("leaves-low"), 0.75)
        low, out = 0.0, []
        for i, x in enumerate(raw):
            low += 0.25 * (x - low)
            gust = max(0.0, 0.45 + 0.35 * math.sin(i / RATE * 1.1) + 0.25 * math.sin(i / RATE * 2.7 + 1))
            flutter = 0.55 + 0.45 * abs(smooth[(i // 40) % n]) 
            out.append((x - low) * gust * flutter * 0.45)
    elif name == "frogs":
        out = [0.0] * n
        at = 0.2
        while at < seconds:
            pitch, gain = rng.uniform(420, 900), rng.uniform(0.04, 0.12)
            for k in range(rng.randint(2, 6)):
                _blip(out, int((at + k * 0.11) * RATE), pitch, 0.07, gain, 0.18)
                _blip(out, int((at + k * 0.11) * RATE), pitch * 2.4, 0.06, gain * 0.35, 0.1)
            at += rng.uniform(0.25, 0.9)
    elif name == "crowd":  # many voices talking at once, no words
        out = [x * 0.04 for x in _noise(n, rng, 0.1)]
        for _ in range(int(seconds * 9)):
            start = rng.randrange(n)
            base = rng.uniform(110, 260)
            word = _call(rng.uniform(0.12, 0.3), [(0, base), (0.5, base * rng.uniform(0.9, 1.25)), (1, base * 0.9)],
                         [(rng.uniform(400, 800), 120, 1.0), (rng.uniform(1100, 2000), 200, 0.5)], rng, 0.1, 0.0, 0.04, 0.08)
            gain = rng.uniform(0.05, 0.2)
            for j, x in enumerate(word):
                if start + j < n:
                    out[start + j] += x * gain
    elif name == "traffic":
        out = [x * (1.5 + 0.7 * math.sin(i / RATE * 0.7)) for i, x in enumerate(_noise(n, rng, 0.03))]
        at = 1.2
        while at < seconds - 0.4:
            for freq in (392, 494):
                _blip(out, int(at * RATE), freq, 0.28, 0.07, 0.0)
            at += rng.uniform(2.5, 5.0)
    elif name == "owl":
        out = [0.0] * n
        for at, length, gain in ((0.0, 0.3, 0.3), (0.45, 0.2, 0.2), (0.75, 0.6, 0.35)):
            _blip(out, int(at / 1.6 * seconds * RATE), 390, length / 1.6 * seconds, gain, -0.08)
    elif name == "splash":
        out = [x * 1.4 * math.exp(-i / RATE * 6) * min(1.0, i / 200) for i, x in enumerate(_noise(n, rng, 0.35))]
        for k in range(12):
            _blip(out, rng.randrange(max(1, n // 2)), rng.uniform(500, 1400), 0.05, rng.uniform(0.05, 0.14), 0.9)
    elif name == "bell":
        out = [sum(g * math.sin(math.tau * f * i / RATE) * math.exp(-i / RATE * d)
                   for f, g, d in ((660, 0.3, 2.2), (1320, 0.14, 3.0), (1783, 0.1, 4.0), (2640, 0.05, 6.0)))
               for i in range(n)]
    elif name == "step":  # heel on soil: a dull thud and a little grit
        out = [x * 2.2 * math.exp(-i / RATE * 38) for i, x in enumerate(_noise(n, rng, 0.08))]
        _blip(out, 0, 95, 0.08, 0.35, -0.3)
    else:
        raise ValueError(f"Unknown sound: {name}")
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
