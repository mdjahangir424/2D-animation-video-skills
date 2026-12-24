#!/usr/bin/env python3
"""Local Streamlit UI for creating animated MP4 videos from stories and narration."""
from __future__ import annotations
import json, re, subprocess, sys, tempfile
from pathlib import Path
from typing import Any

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

def build_scene_config(story: str, audio_path: str, duration: float,
                       aspect: str = "9:16", style: str = "Storybook",
                       shirt_color: str = "#2563EB",
                       font_path: str | None = None) -> dict[str, Any]:
    captions = split_story(story)
    if not captions:
        raise ValueError("Please enter a Bengali or English story.")
    width, height = (720,1280) if aspect == "9:16" else (1280,720)
    palettes = {
        "Storybook": [("#172B4D","#7297B8"),("#173B35","#83B49A"),("#49304F","#C28C9D")],
        "Cinematic": [("#101B35","#405D83"),("#1D2938","#8B705B"),("#30243F","#8C6682")],
        "Bright Cartoon": [("#315A86","#F4C77A"),("#2F766B","#B7DDA0"),("#754D82","#F0A6A0")],
    }
    palette = palettes.get(style, palettes["Storybook"])
    durations = allocate_durations(captions, duration)
    size = min(width,height)*(0.39 if aspect == "9:16" else 0.34)
    scenes = []
    for i,(caption,seconds) in enumerate(zip(captions,durations)):
        top,bottom = palette[i%len(palette)]
        scenes.append({
            "duration":seconds,
            "background":{"type":"gradient","top":top,"bottom":bottom,
                "glow":{"x":width*.5,"y":height*.58,"radius":width*.34,
                        "color":"#FFF0C2","opacity":.12}},
            "background_objects":[
                {"type":"circle","x":width*.82,"y":height*.16,
                 "r":min(width,height)*.055,"color":"#F8D98A"},
                {"type":"rect","x":width*.5,"y":height*.96,
                 "w":width,"h":height*.12,"color":"#263B37"}],
            "transition":{"type":"fade","duration":.35},
            "camera":{"from":{"zoom":1.0},"to":{"zoom":1.035},"easing":"smooth"},
            "objects":[
                {"type":"text","x":width*.5,"y":height*(.22 if aspect=="9:16" else .20),
                 "text":caption,"size":int(min(width,height)*.043),
                 "max_width":int(width*.84),"color":"#FFFFFF",
                 "anchor":"mm","align":"center","spacing":12},
                {"type":"person","x":width*.5,"y":height*.91,"size":size,
                 "shirt":shirt_color,"pants":"#253044","hair":"#211D25",
                 "arm_pose":["swing","wave","hands_on_hips"][i%3],
                 "walk":i%3==0,"expression":"smile","lip_sync":True,
                 "blink_period":3.4}]})
    cfg={"width":width,"height":height,"fps":24,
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

def run_app() -> None:
    import streamlit as st
    st.set_page_config(page_title="Bangla Animation Studio",page_icon="🎬",layout="wide")
    st.title("🎬 Bangla Animation Studio")
    st.caption("আপনার গল্প ও ভয়েস থেকে 2D অ্যানিমেশন ভিডিও তৈরি করুন")
    st.info("প্রথম MVP: গল্পের দৃশ্য, ব্যাকগ্রাউন্ড, চরিত্র ও মুখের নড়াচড়া তৈরি হয়। বর্তমান lip-sync অডিওর শব্দ-শক্তি অনুযায়ী; নিখুঁত বাংলা phoneme alignment নয়।")
    with st.form("generator_form"):
        story=st.text_area("বাংলা গল্প / স্ক্রিপ্ট",height=180,placeholder="এখানে আপনার গল্প লিখুন...")
        audio=st.file_uploader("ভয়েস / narration upload",type=["wav","mp3","m4a","aac","ogg","flac"])
        c1,c2,c3=st.columns(3)
        with c1: aspect=st.selectbox("ভিডিও অনুপাত",["9:16","16:9"])
        with c2: style=st.selectbox("ভিজ্যুয়াল স্টাইল",["Storybook","Cinematic","Bright Cartoon"])
        with c3: shirt=st.selectbox("চরিত্রের পোশাক",["#2563EB","#D9485F","#15806D","#7C3AED"])
        font=st.file_uploader("বাংলা ফন্ট (ঐচ্ছিক .ttf)",type=["ttf","otf"])
        submitted=st.form_submit_button("অ্যানিমেশন তৈরি করুন",type="primary")
    if not submitted: return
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
            config=build_scene_config(story,str(audio_path),seconds,aspect,style,shirt,font_path)
        st.write(f"দৃশ্য: {len(config['scenes'])}টি · অডিও: {seconds:.1f} সেকেন্ড")
        with st.spinner("ভিডিও render হচ্ছে..."):
            output=work/"animation.mp4"; render_video(config,str(output))
        st.success("ভিডিও তৈরি হয়েছে!")
        st.video(str(output))
        st.download_button("MP4 ডাউনলোড করুন",output.read_bytes(),
                           file_name="bangla_animation.mp4",mime="video/mp4")
        with st.expander("তৈরি হওয়া scene JSON দেখুন"):
            st.code(json.dumps(config,ensure_ascii=False,indent=2),language="json")
    except FileNotFoundError as exc:
        st.error(f"{exc}\nFFmpeg ও FFprobe ইনস্টল করে PATH-এ যোগ করুন।")
    except subprocess.CalledProcessError as exc:
        st.error(f"Render ব্যর্থ হয়েছে: {exc}")
    except Exception as exc:
        st.exception(exc)

if __name__=="__main__":
    run_app()
