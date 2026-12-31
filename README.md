# 🎬 2D Animation Video Skill

**বাংলা গল্প লিখুন, 2D কার্টুন ভিডিও (MP4) পান।** কথা বলা চরিত্র, গ্রাম-বাংলার দৃশ্য, ক্যাপশন, আর প্রাকৃতিক সাউন্ডসহ — Claude Code-এর স্কিল হিসেবে অথবা সরাসরি Python দিয়ে।

*Turn a short script into a narrated 2D cartoon video. Works as a Claude Code skill or as a plain Python tool.*

![গ্রামের দৃশ্যে চারটি চরিত্র, একটি ছাগল ও মুরগি](docs/images/preview.png)

## 📦 Claude Code-এ ইনস্টল

### ১. যা লাগবে

| দরকার | Windows | macOS | Ubuntu / Debian |
|---|---|---|---|
| Git | `winget install Git.Git` | `brew install git` | `sudo apt install git` |
| Python 3.10+ | `winget install Python.Python.3.12` | `brew install python` | `sudo apt install python3 python3-pip python3-venv` |
| FFmpeg | `winget install Gyan.FFmpeg` | `brew install ffmpeg` | `sudo apt install ffmpeg` |

ইনস্টলের পর টার্মিনাল একবার বন্ধ করে আবার খুলুন।

### ২. স্কিল নামান

**macOS / Linux**

```bash
git clone https://github.com/mdjahangir424/2D-animation-video-skills.git ~/.claude/skills/2d-animation-video
python3 -m pip install -r ~/.claude/skills/2d-animation-video/requirements.txt
```

**Windows (PowerShell)**

```powershell
git clone https://github.com/mdjahangir424/2D-animation-video-skills.git "$env:USERPROFILE\.claude\skills\2d-animation-video"
python -m pip install -r "$env:USERPROFILE\.claude\skills\2d-animation-video\requirements.txt"
```

`pip` যদি `externally-managed-environment` বলে, একটি virtual environment বানিয়ে (`python3 -m venv .venv && source .venv/bin/activate`) তার ভেতরে ইনস্টল করুন, আর Claude Code-ও সেই টার্মিনাল থেকেই চালান।

### ৩. পরীক্ষা করুন

```bash
python3 ~/.claude/skills/2d-animation-video/scripts/install_skill.py --check
```

Windows-এ:

```powershell
python "$env:USERPROFILE\.claude\skills\2d-animation-video\scripts\install_skill.py" --check
```

সব লাইনে `OK` এলে প্রস্তুত।

### ৪. ব্যবহার করুন

Claude Code খুলে লিখুন:

```text
/2d-animation-video রাহিম আর তার দাদুর বৃষ্টির দিনের ৩০ সেকেন্ডের গল্প বানাও
```

অথবা সাধারণভাবে বলুন, "একটা গ্রামের কার্টুন ভিডিও বানাও" — Claude নিজেই স্কিলটি বেছে নিতে পারে। স্কিলটি না দেখালে `/reload-skills` চালান বা Claude Code নতুন করে খুলুন।

### 🔄 আপডেট

```bash
git -C ~/.claude/skills/2d-animation-video pull
```

Windows-এ:

```powershell
git -C "$env:USERPROFILE\.claude\skills\2d-animation-video" pull
```

### অন্যভাবে ইনস্টল

রেপো আগে থেকেই clone করা থাকলে, রেপোর ভেতর থেকে:

| কী চান | কমান্ড |
|---|---|
| সব প্রজেক্টের জন্য | `python scripts/install_skill.py` |
| শুধু একটি প্রজেক্টে | `python scripts/install_skill.py --project /path/to/project` |
| `.skill` ফাইল (zip) বানাতে | `python scripts/install_skill.py --package 2d-animation-video.skill` |

`.skill` ফাইলটি `~/.claude/skills/` ফোল্ডারে unzip করলেই ইনস্টল হয়। claude.ai-তে ব্যবহার করতে চাইলে Skills সেটিংস থেকে আপলোড করা যায় (অ্যাকাউন্টে অনুমতি থাকলে)।

### 🛠️ সমস্যা হলে

| সমস্যা | সমাধান |
|---|---|
| `MISSING FFmpeg` | FFmpeg ইনস্টল করে নতুন টার্মিনাল খুলুন |
| `MISSING Pillow raqm` (বাংলা ভাঙা দেখায়) | Windows: [FriBiDi](https://pillow.readthedocs.io/en/stable/installation/building-from-source.html) ইনস্টল করুন; macOS: `brew install fribidi`; Linux: `sudo apt install libfribidi0` |
| `python` পাওয়া যায় না | `python3` (Windows-এ `py`) ব্যবহার করুন |

## 🚀 সরাসরি ব্যবহার

```bash
python -m pip install -r requirements.txt
python story.py examples/story.txt story.mp4                            # স্ক্রিপ্ট থেকে ভিডিও
python render.py --preview examples/dialogue_story.json preview.png     # আগে ছবি দেখে নিন
python render.py examples/dialogue_story.json output.mp4                # JSON থেকে ভিডিও
```

স্ক্রিপ্ট দেখতে এমন:

```text
রাহিম = boy
মা = woman

@ village | morning
এক সকালে রাহিম বাইরে বের হচ্ছিল।
মা (wave): রাহিম, কোথায় যাচ্ছ?
রাহিম (happy): মাঠে যাচ্ছি, মা!
```

### বাংলা ভয়েস (ঐচ্ছিক)

```bash
python -m pip install -r requirements-voice.txt
python story.py examples/story.txt story.mp4 --voice
```

`--voice` edge-tts ব্যবহার করে (Microsoft-এর অনলাইন ভয়েসের অনানুষ্ঠানিক client): ইন্টারনেট লাগে এবং প্রতিটি সংলাপ Microsoft-এর কাছে পাঠানো হয়। ভয়েস ছাড়া ভিডিওতে কথার আওয়াজ থাকে না।

### রেকর্ড করা কথার সাথে ঠোঁট মেলানো (ঐচ্ছিক)

```bash
python -m pip install -r requirements-speech.txt
python voice/speech_alignment.py narration.wav --model small --output speech_alignment.json
```

সময়গুলো অনুমানভিত্তিক, তাই ভিডিও দেখে মিলিয়ে নিন। বিস্তারিত: [SKILL.md](SKILL.md)।

### Studio অ্যাপ

```bash
python -m pip install -r requirements-app.txt
python -m streamlit run app.py
```

Windows-এ `run_windows.bat` চালালেও হয়।

## ✨ কী কী আছে

- **৬২টি চরিত্র** — জেলে, তাঁতি, গার্মেন্টস ও গরিব পরিবার এবং নানা পেশার [৫০টি চরিত্র](docs/CHARACTERS.md), সাথে `boy`, `girl`, `man`, `woman`, `elder`, `teacher`, `farmer`, `fisherman`, `bou`, `dadi`, `rakhal`, `kishori`
- **১০টি হাতের ভঙ্গি**, ৬টি অভিব্যক্তি, হাঁটা, দৌড়, বসা, লাফ, চোখের পলক, ঠোঁট নড়া
- **১১টি পরিবেশ** — গ্রাম, নদী, ধানক্ষেত, বাজার, বন, সমুদ্রতীর, পার্ক, শহর, রাত, ঘর, শ্রেণিকক্ষ
- **১০টি প্রাণী** — গরু, ছাগল, বিড়াল, কুকুর, হাঁস, মুরগি, মোরগ, ছানা, মাছ, প্রজাপতি
- বৃষ্টি, ঝড়, তুষার, ঝরাপাতা, কুয়াশা; দিন, সকাল, সূর্যাস্ত, রাত
- প্রকৃতির শব্দ, পশুপাখির ডাক, পায়ের আওয়াজ; ব্যাকগ্রাউন্ড মিউজিক ডিফল্টে বন্ধ (চাইলে চালু করা যায়)
- ক্যাপশন, স্পিচ বাবল, ক্যামেরা শট ও দৃশ্য বদলের effect
- 16:9 ও 9:16 MP4

**সীমাবদ্ধতা:** চরিত্রগুলো flat 2D, শুধু সামনে ও পাশ থেকে দেখা যায়; ছবির মতো বাস্তব নয়।

## 🎞️ মোশন গ্রাফিক্স

কার্টুন চরিত্র ছাড়াই টাইটেল, ইনফোগ্রাফিক, প্রোমো, লোয়ার থার্ড ও আউট্রো বানান।

```bash
python motion.py --preview examples/motion_showcase.json sheet.png
python motion.py examples/motion_showcase.json showcase.mp4
```

সব অপশন: [মোশন গ্রাফিক্স গাইড](docs/MOTION_GRAPHICS.md)

## 🗂️ প্রজেক্টের গঠন

| Path | What is in it |
|---|---|
| `SKILL.md` | Instructions Claude follows: script and JSON format |
| `render.py`, `story.py`, `app.py` | Render a scene file, turn a script into video, open the Studio app |
| `engine/` | Drawing: characters, animals, places, weather, movement |
| `direction/` | Acting, camera and story planning |
| `motion.py`, `motiongfx/` | Motion graphics: templates, animation, transitions, export |
| `audio/`, `voice/` | Sounds, music, mixing; Bangla speech and alignment |
| `studio/` | Studio app editor and timeline |
| `qa/`, `scripts/`, `tests/` | Checks, install and benchmark scripts, automated tests |
| `examples/`, `assets/`, `docs/` | Samples, bundled Bangla font, guides |

`_paths.py` makes the folders importable. In your own Python script, `import _paths` first.

## 📚 আরও

- [SKILL.md](SKILL.md) — পুরো দৃশ্য ফরম্যাট
- [Quality checks](docs/QA.md)
- [Development status](docs/DEVELOPMENT_STATUS.md) ও [Roadmap](docs/NEXT_GENERATION_ROADMAP.md)

The root `VERSION` file is the single source of truth for the Windows installer version.

## 📄 License

[MIT License](LICENSE). The bundled Noto Sans Bengali font keeps its own SIL Open Font License (`assets/fonts/OFL.txt`).
