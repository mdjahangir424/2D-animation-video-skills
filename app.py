#!/usr/bin/env python3
"""Local Streamlit UI for creating animated MP4 videos from stories and narration."""
from __future__ import annotations
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[0]))
import _paths  # noqa: E402,F401  (adds the project folders)

import difflib, functools, importlib.util, json, math, re, subprocess, sys, tempfile, unicodedata
from pathlib import Path
from typing import Any

import cast
from characters import PRESETS

ROOT = Path(__file__).resolve().parent
RENDERER = ROOT / "render.py"

def split_story(story: str, max_scenes: int = 8) -> list[str]:
    cleaned = re.sub(r"\s+", " ", story).strip()
    if not cleaned:
        return []
    parts = [p.strip() for p in re.split(r"(?<=[.!?।])\s+", cleaned) if p.strip()]
    if len(parts) <= max_scenes:
        return parts
    return [" ".join(parts[round(i*len(parts)/max_scenes):round((i+1)*len(parts)/max_scenes)])
            for i in range(max_scenes)]

def allocate_durations(captions: list[str], total_seconds: float) -> list[float]:
    if not captions or total_seconds <= 0:
        raise ValueError("A story and positive narration duration are required.")
    weights = [max(1, len(c)) for c in captions]
    return [total_seconds*w/sum(weights) for w in weights]

def _letters(text: str) -> str:
    """Letters, vowel signs and digits only, for comparing script with transcript."""
    return "".join(c for c in unicodedata.normalize("NFC", text).lower()
                   if unicodedata.category(c)[0] in "LMN")

def align_words(script: list[str], heard: list[dict]) -> list[tuple[float,float]] | None:
    """Give each script word a (start, end) from the transcript's word times.

    Matching is by character, so small transcription spelling errors are tolerated.
    Returns None when the voice does not resemble the script.
    """
    chars, times = [], []
    for w in heard:
        text = _letters(w["word"])
        step = (w["end"]-w["start"])/max(1,len(text))
        for i,c in enumerate(text):
            chars.append(c); times.append((w["start"]+i*step, w["start"]+(i+1)*step))
    wanted = "".join(_letters(w) for w in script)
    if not wanted or not chars:
        return None
    found: list = [None]*len(wanted)
    matcher = difflib.SequenceMatcher(None, wanted, "".join(chars), autojunk=False)
    for a,b,n in matcher.get_matching_blocks():
        for i in range(n):
            found[a+i] = times[b+i]
    # Single letters match by chance in any two Bangla sentences, so only runs count.
    solid = sum(n for _,_,n in matcher.get_matching_blocks() if n >= 3)
    if solid < 0.5*len(wanted):
        return None
    i = 0
    while i < len(found):  # spread unmatched letters over the gap around them
        if found[i] is None:
            j = i
            while j < len(found) and found[j] is None: j += 1
            left = found[i-1][1] if i else times[0][0]
            right = max(left, found[j][0] if j < len(found) else times[-1][1])
            step = (right-left)/(j-i)
            for k in range(i,j):
                found[k] = (left+(k-i)*step, left+(k-i+1)*step)
            i = j
        i += 1
    spans, pos, last = [], 0, 0.0
    for word in script:
        n = len(_letters(word))
        start, end = (found[pos][0], found[pos+n-1][1]) if n else (last, last)
        spans.append((start,end)); pos += n; last = end
    return spans

def has_bengali(text: str) -> bool:
    return any("\u0980" <= c <= "\u09ff" for c in text)

@functools.lru_cache(maxsize=1)
def _whisper(model_size: str):
    """Loading the model takes seconds, so keep it for later videos."""
    from faster_whisper import WhisperModel
    return WhisperModel(model_size, device="auto", compute_type="int8")

def transcribe_words(path: str, model_size: str = "small", language: str | None = None,
                     initial_prompt: str | None = None) -> list[dict]:
    """Word timestamps from faster-whisper (optional dependency).

    A supplied story prompt helps Whisper preserve Bengali script and story-specific
    words instead of returning a Latin transliteration.
    """
    options = {"language": language, "word_timestamps": True, "vad_filter": True}
    if initial_prompt:
        options["initial_prompt"] = initial_prompt
    segments, _ = _whisper(model_size).transcribe(path, **options)
    return [{"word":w.word.strip(),"start":float(w.start),"end":float(w.end)}
            for seg in segments for w in (seg.words or [])]

def bengali_phonemes(words: list[dict]) -> list[dict]:
    """Estimated mouth-shape timeline; empty if phonemizer or eSpeak NG is missing."""
    try:
        from phonemizer import phonemize
        from phonemizer.separator import Separator
        from speech_alignment import build_phoneme_timeline, setup_espeak
        setup_espeak()
        sep = Separator(phone=" ", word=" | ")
        return build_phoneme_timeline(words, lambda word: phonemize(
            [word], language="bn", backend="espeak", separator=sep, strip=True)[0].replace("|"," "))
    except (ImportError, RuntimeError):
        return []

def build_scene_config(story: str, audio_path: str, duration: float,
                       aspect: str = "9:16", style: str = "Storybook",
                       shirt_color: str = "#2563EB",
                       font_path: str | None = None,
                       character: str = "boy", environment: str = "park",
                       weather: str | None = None, time_of_day: str = "day",
                       words: list[dict] | None = None,
                       phonemes: bool = False) -> dict[str, Any]:
    import story as script_story
    captions = split_story(story)
    if not captions:
        raise ValueError("Please enter a Bengali or English story.")
    width, height = (720,1280) if aspect == "9:16" else (1280,720)
    fps = 24
    tokens = [c.split() for c in captions]
    script = [w for group in tokens for w in group]
    spans = align_words(script, words) if words else None
    if spans:
        firsts = [sum(map(len,tokens[:i])) for i in range(len(tokens))]
        starts = [0.0] + [spans[i][0] for i in firsts[1:]]
    else:
        lengths = allocate_durations(captions, duration)
        starts = [sum(lengths[:i]) for i in range(len(lengths))]
        spans = []
        for group,begin,length in zip(tokens,starts,lengths):
            total = sum(map(len,group))
            for w in group:
                spans.append((begin, begin+length*len(w)/total)); begin = spans[-1][1]
    # Cut scenes on whole frames so rounding never drifts away from the voice.
    cuts = [round(t*fps) for t in starts] + [math.ceil(duration*fps)]
    for i in range(1,len(cuts)):
        cuts[i] = max(cuts[i], cuts[i-1]+1)
    # English words keep audio-driven lip-sync; the Bengali voice would mangle them.
    mouth = (bengali_phonemes([{"word":w,"start":a,"end":b} for w,(a,b) in zip(script,spans) if has_bengali(w)])
             if phonemes and has_bengali(story) else [])
    portrait = aspect == "9:16"
    size = min(width,height)*(0.62 if portrait else 0.50)
    scenes = []
    index = 0
    for i,group in enumerate(tokens):
        begin = cuts[i]/fps
        # Just under a whole frame so the renderer's ceil() gives the intended count.
        # Derive every scene duration from its exact frame interval. Applying
        # the same epsilon to the final scene prevents ceil() from adding an
        # extra frame when the last boundary follows rounded sentence starts.
        seconds = max(1/fps, (cuts[i+1]-cuts[i])/fps - 1e-9)
        timed = list(zip(group, spans[index:index+len(group)])); index += len(group)
        lines = []
        for k in range(0,len(timed),4):  # short lines keep the highlight close to the voice
            part = timed[k:k+4]
            a = max(0.0, part[0][1][0]-begin)
            b = max(a+0.1, part[-1][1][1]-begin)
            lines.append({"start":a,"end":b,"text":" ".join(w for w,_ in part)})
        # A word can straddle a scene cut; keep only the part inside this scene.
        local = [{"start":a,"end":b,"phoneme":p["phoneme"]} for p in mouth
                 for a,b in [(max(0.0,p["start"]-begin), min(seconds,p["end"]-begin))] if b>a]
        scenes.append({
            "captions":lines,
            "mood":"calm",
            "sounds":script_story.scene_sounds(environment,time_of_day,weather,seconds),
            "duration":seconds,
            "environment":environment,
            "time":time_of_day,
            **({"weather":weather} if weather else {}),
            "transition":{"type":"fade" if i==0 else "crossfade","duration":min(.4,seconds/3)},
            "camera":{"from":{"zoom":1.0},"to":{"zoom":1.06},"easing":"smooth"},
            "objects":[
                {"type":"person","preset":character,"x":width*.5,"y":height*(.82 if portrait else .83),
                 "size":size,"shirt":shirt_color,
                 "arm_pose":["explain","wave","point","swing"][i%4],
                 "lip_sync":True,"blink_period":3.4,
                 **({"phonemes":local} if local else {})}]})
    cfg={"width":width,"height":height,"fps":fps,
         "audio":str(Path(audio_path).resolve()),"scenes":scenes}
    if font_path:
        cfg["font"]=str(Path(font_path).resolve())
    return cfg

def probe_audio_duration(path: str) -> float:
    result=subprocess.run(["ffprobe","-v","error","-show_entries","format=duration",
        "-of","default=noprint_wrappers=1:nokey=1",path],
        check=True,capture_output=True,text=True)
    seconds=float(result.stdout.strip())
    if seconds<=0: raise ValueError("The uploaded audio has no usable duration.")
    return seconds

def render_video(config: dict[str,Any], output_path: str) -> None:
    if not RENDERER.is_file(): raise FileNotFoundError(f"Renderer not found: {RENDERER}")
    config_path=Path(output_path).with_suffix(".scene.json")
    config_path.write_text(json.dumps(config,ensure_ascii=False,indent=2),encoding="utf-8")
    command = ([sys.executable, "--render", str(config_path), output_path]
               if getattr(sys, "frozen", False)
               else [sys.executable, str(RENDERER), str(config_path), output_path])
    subprocess.run(command, cwd=ROOT, check=True)

SAMPLE_SCRIPT = """রাহিম = boy
মা = woman

@ village | morning
* birds
সকালে রাহিম বাইরে যাচ্ছিল।
মা (wave): রাহিম, কোথায় যাচ্ছ?
রাহিম (happy): মাঠে যাচ্ছি, মা!

@ field | day | rain
+ cow
রাহিম (surprised, closeup): বৃষ্টি এসে গেল!
"""

def script_page(st) -> None:
    """Dialogue script in; preview, edit, then render."""
    import editor, story
    with st.form("script_form"):
        text=st.text_area("স্ক্রিপ্ট",value=SAMPLE_SCRIPT,height=320)
        aspect=st.selectbox("ভিডিও অনুপাত",["16:9","9:16"])
        voiced=st.checkbox("অটো বাংলা কণ্ঠ (ইন্টারনেট লাগবে)",
                           help="প্রতিটা লাইনের লেখা Microsoft-এর অনলাইন সার্ভিসে যায়। "
                                "প্রিভিউতে লেখা বদলালে কণ্ঠ বদলাবে না; স্ক্রিপ্টে বদলে আবার প্রিভিউ করুন।")
        submitted=st.form_submit_button("প্রিভিউ দেখুন")
    if submitted:
        try:
            import tts
            config=story.build(text,portrait=aspect=="9:16",speak=tts.synthesize if voiced else None)
            editor.new_project(st,config,"bangla_story.mp4")
        except ValueError as exc:
            st.session_state.pop("project",None); st.error(str(exc))
    editor.show(st,render_video)

def build_generator_config(story: str, audio_path: str, seconds: float, aspect: str,
                          shirt: str, font_path: str | None, character: str,
                          environment: str, words: list[dict] | None,
                          weather: str, time_of_day: str) -> dict[str, Any]:
    """Build the Streamlit generator config using explicit, unambiguous options."""
    return build_scene_config(
        story, audio_path, seconds,
        aspect=aspect,
        style="Storybook",
        shirt_color=shirt,
        font_path=font_path,
        character=character,
        environment=environment,
        weather=None if weather == "none" else weather,
        time_of_day=time_of_day,
        words=words,
        phonemes=True,
    )


def run_app() -> None:
    import streamlit as st
    st.set_page_config(page_title="Bangla Animation Studio",page_icon="🎬",layout="wide")
    st.title("🎬 Bangla Animation Studio")
    st.caption("আপনার গল্প ও ভয়েস থেকে 2D অ্যানিমেশন ভিডিও তৈরি করুন")
    import voice_ui
    voice_ui.render_voice_settings(st)
    import render
    text_diagnostics = render.text_rendering_diagnostics()
    if text_diagnostics["warning"]:
        st.warning(text_diagnostics["warning"])
    else:
        st.caption("বাংলা ফন্ট শেপিং: libraqm/HarfBuzz সক্রিয়।")
    if importlib.util.find_spec("faster_whisper") is None:
        st.info("ভয়েস-সিঙ্কের জন্য requirements-speech.txt ইনস্টল করুন।")
    else:
        st.caption("ভয়েস-সিঙ্ক চালু। প্রথমবার স্পিচ মডেল (প্রায় ৫০০ MB) ডাউনলোড হবে, তখন ইন্টারনেট লাগবে। সময়গুলো আনুমানিক।")
    mode=st.radio("পদ্ধতি",["গল্প + ভয়েস","সংলাপ স্ক্রিপ্ট"],horizontal=True)
    if mode=="সংলাপ স্ক্রিপ্ট":
        if st.session_state.get("mode")!=mode: st.session_state.pop("project",None)
        st.session_state["mode"]=mode
        script_page(st); return
    import editor
    if st.session_state.get("mode")!=mode: st.session_state.pop("project",None)
    st.session_state["mode"]=mode
    with st.form("generator_form"):
        story=st.text_area("বাংলা গল্প / স্ক্রিপ্ট",height=180,placeholder="এখানে আপনার গল্প লিখুন...")
        audio=st.file_uploader("ভয়েস / narration upload",type=["wav","mp3","m4a","aac","ogg","flac"])
        c1,c2,c3,c4=st.columns(4)
        with c1: aspect=st.selectbox("ভিডিও অনুপাত",["9:16","16:9"])
        with c2: environment=st.selectbox("ব্যাকগ্রাউন্ড",["park","village","river","room","classroom","city","night","field","forest","beach","market"])
        with c3: character=st.selectbox("চরিত্র", list(PRESETS), format_func=lambda key: cast.LABELS.get(key, key))
        with c4: shirt=st.selectbox("চরিত্রের পোশাক",["#2563EB","#D9485F","#15806D","#7C3AED"])
        c5,c6=st.columns(2)
        with c5: weather=st.selectbox("আবহাওয়া",["none","rain","storm","snow","leaves","fog"])
        with c6: time_of_day=st.selectbox("সময়",["day","morning","sunset","night"])
        speech_model=st.selectbox(
            "বাংলা ভয়েস শনাক্তকরণ মডেল",
            ["small","medium"],
            index=0,
            format_func=lambda value: (
                "Small — দ্রুত, কম RAM" if value == "small"
                else "Medium — সম্ভাব্য ভালো শনাক্তকরণ, বেশি RAM ও সময়"
            ),
            help="৮ GB RAM-এর কম্পিউটারে Small বেছে নিন। Medium ঐচ্ছিক; ধীরগতির হতে পারে।",
        )
        font=st.file_uploader("বাংলা ফন্ট (ঐচ্ছিক .ttf)",type=["ttf","otf"])
        submitted=st.form_submit_button("প্রিভিউ দেখুন")
    if not submitted:
        editor.show(st,render_video); return
    st.session_state.pop("project",None)
    if not story.strip() or audio is None:
        st.error("গল্প লিখুন এবং ভয়েস ফাইল আপলোড করুন।"); return
    work=Path(tempfile.mkdtemp(prefix="bangla_animation_"))
    audio_path=work/("narration"+Path(audio.name).suffix.lower())
    audio_path.write_bytes(audio.getvalue())
    font_path=None
    if font:
        font_path=str(work/font.name); Path(font_path).write_bytes(font.getvalue())
    try:
        with st.spinner("অডিও বিশ্লেষণ ও দৃশ্য তৈরি হচ্ছে..."):
            seconds=probe_audio_duration(str(audio_path))
            words=None
            try:
                words=transcribe_words(
                    str(audio_path),
                    model_size=speech_model,
                    language="bn" if has_bengali(story) else "en",
                    initial_prompt=story if has_bengali(story) else None,
                )
            except Exception as exc:  # optional feature: fall back to estimated timing
                st.warning(f"ভয়েস থেকে সময় বের করা যায়নি, আনুমানিক সময় ব্যবহার হবে। ({exc})")
            if words and not align_words(story.split(),words):
                st.warning(
                    "ভয়েসের সাথে স্ক্রিপ্টের শব্দ মেলেনি। "
                    "ভয়েস পরিষ্কার করে দিন বা Medium মডেল বেছে আবার চেষ্টা করুন; "
                    "এখন আনুমানিক সময় ব্যবহার হবে।"
                )
            config=build_generator_config(
                story, str(audio_path), seconds, aspect, shirt, font_path,
                character, environment, words, weather, time_of_day
            )
        st.write(f"দৃশ্য: {len(config['scenes'])}টি · অডিও: {seconds:.1f} সেকেন্ড")
        editor.new_project(st,config,"bangla_animation.mp4")
    except FileNotFoundError as exc:
        st.error(f"{exc}\nFFmpeg ও FFprobe ইনস্টল করে PATH-এ যোগ করুন।")
    except Exception as exc:
        st.exception(exc)
    editor.show(st,render_video)

if __name__=="__main__":
    run_app()
