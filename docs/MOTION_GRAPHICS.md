# মোশন গ্রাফিক্স গাইড

```bash
python motion.py project.json out.mp4            # .mov, .webm, .gif, বা *_png ফোল্ডার
python motion.py --preview project.json sheet.png
python motion.py --draft project.json test.mp4   # অর্ধেক সাইজে দ্রুত দেখা
python motion.py --format 9:16 --theme lime project.json reel.mp4
python motion.py --list
```

## Project

```json
{"format": "16:9", "theme": "midnight", "fps": 30,
 "scenes": [
   {"template": "intro", "title": "শিরোনাম", "subtitle": "উপশিরোনাম"},
   {"template": "bullets", "title": "বিষয়", "items": ["এক", "দুই"], "transition": "push"}
 ]}
```

| Key | Values |
|---|---|
| `format` | `16:9`, `9:16`, `1:1`, `4:5` |
| `fps` | 24, 25, 30, 50, 60 |
| `scale` | 0.1–2 (2 gives 4K for 16:9) |
| `theme` | `midnight`, `clean`, `sunset`, `lime`, `forest` |
| `brand` | `{"colors": {"primary": "#E11D48"}, "logo": "logo.png", "font": "brand.ttf"}` |
| `effects` | `brightness`, `contrast`, `saturation`, `vignette` (0–1), `grain` (0–1) |
| `motion_blur` | 1–8 samples (slower) |
| `audio` | voiceover file |
| `music`, `music_volume` | your own music file; there is none by default |
| `auto_sfx` | `true` adds a swish at each transition |
| `captions` / `srt` | `[{"start", "end", "text"}]` or an SRT file; style with `caption_style` |

File paths are relative to the project file.

## Templates

Every scene takes `duration`, `transition`, `background`, `camera`, `sounds` and extra `layers`.

| Template | Fields |
|---|---|
| `intro` | `title`, `subtitle`, `logo` |
| `title` | `title`, `subtitle` |
| `bullets` | `items` (up to about 6), `title`, `step` |
| `stats` | `items`: `[{"value", "label", "prefix", "suffix", "decimals", "bangla"}]` (up to 4), `title` |
| `chart` | `data`: `[{"label", "value"}]`, `chart`: `bar`/`line`/`pie`/`donut`, `title`, `suffix` |
| `quote` | `quote`, `author` |
| `steps` | `items` (up to 5), `title` |
| `comparison` | `left`, `right`: `{"title", "items"}`, `title` |
| `lower_third` | `name`, `role` (transparent background) |
| `logo_reveal` | `logo`, `title` |
| `outro` | `title`, `button`, `subtitle` |
| `image_focus` | `src` (picture or video), `title`, `subtitle` |

## Layers

Layers draw in order. Types: `text`, `shape`, `image`, `video`, `chart`, `counter`, `particles`, `group`.

Common keys: `x`, `y` (numbers in a 1080-short-side canvas, or `"50%"`), `anchor`, `scale`, `rotation`,
`opacity`, `blur`, `start`, `end`, `shadow`, `glow`, `blend` (`normal`, `add`, `screen`, `multiply`).

```json
{"type": "text", "text": "নতুন অফার", "size": 96, "weight": "Bold", "color": "accent",
 "x": "50%", "y": "40%", "in": {"type": "pop", "delay": 0.2, "duration": 0.7}, "out": "fade",
 "loop": {"type": "float"}, "shadow": true}
```

- **text:** `reveal` (`typewriter`, `words`, `lines`, `rise_words`), `align`, `max_width`, `max_lines`,
  `box`, `stroke`, `stroke_width`
- **shape:** `shape` (`rect`, `ellipse`, `ring`, `line`, `polygon`, `star`, `path`), `w`, `h`, `radius`,
  `fill` (colour or `{"gradient": [...], "angle": 90}`), `stroke`, `stroke_width`, `progress`
- **image / video:** `src`, `w`, `h`, `fit` (`cover`, `contain`, `stretch`), `radius`; video also `trim`,
  `loop_video`. A video layer uses the picture only; add its sound with `audio`.
- **counter:** `from`, `to`, `decimals`, `prefix`, `suffix`, `bangla`
- **particles:** `kind` (`dots`, `confetti`, `sparkle`, `snow`), `count`, `seed`
- **group:** `w`, `h`, `layers` (positions are inside the group)

### Keyframes

Times are seconds from the layer's start. Works for `x`, `y`, `scale`, `rotation`, `opacity`, `blur`,
`progress`, `w`, `h`, `size`. `ease` is a name from `--list` or a bezier `[x1, y1, x2, y2]`.

```json
"keyframes": {"x": [{"t": 0, "v": "10%"}, {"t": 1.5, "v": "80%", "ease": [0.2, 0.8, 0.2, 1]}]}
```

## Scene

- `background`: `{"type": "solid|gradient|grid|dots|blobs|rays|transparent"}`
- `camera`: `{"zoom": 1, "zoom_to": 1.15, "x": 0, "x_to": 100, "shake": 6}`
- `transition`: `cut`, `fade`, `crossfade`, `slide`, `push`, `wipe`, `iris`, `zoom`, `whip`, `blinds`,
  `glitch`, `color_sweep`

## Transparent overlays

A `transparent` background exports to `.mov` (ProRes 4444) or `.webm` for use in a video editor.

## Not included

No 3D, motion tracking, rotoscoping, Lottie/SVG import or drag-and-drop editor. The Studio app
(`app.py`) does not edit motion projects yet.
