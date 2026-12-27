"""Preview and scene editor for the Streamlit app.

A project is a built scene config. Edits are applied to a copy of it, so
choosing "as it is" again always brings the original back.
"""
from __future__ import annotations

import copy
import json
import subprocess
import tempfile
from pathlib import Path

import asset_manager
import project_store
import render
import sfx
import story
from environments import NAMES as ENVIRONMENTS
from weather import TIMES, WEATHER

SHOTS = ("auto", "wide", "medium", "closeup")


def text_items(scene: dict) -> list[tuple[str, int, str]]:
    """Every editable line of a scene as (list name, index, text)."""
    return [(key, i, item.get("text", ""))
            for key in ("captions", "objects")
            for i, item in enumerate(scene.get(key, []))
            if key == "captions" or item.get("type") == "bubble"]


def apply_edits(config: dict, edits: list[dict]) -> dict:
    """Copy of `config` with one dict of changes per scene.

    Keys: environment, time, weather ("none" clears it), shot (see SHOTS) and
    mood ("none" is silent), texts {(list name, index): new text}. An emptied line is removed.
    """
    result = copy.deepcopy(config)
    for scene, edit in zip(result["scenes"], edits):
        before = (scene.get("environment"), scene.get("time", "day"), scene.get("weather") or "none")
        for (key, i), text in edit.get("texts", {}).items():
            scene[key][i]["text"] = text.strip()
        for key in ("captions", "objects"):
            if key in scene:
                scene[key] = [o for o in scene[key] if o.get("text", True) != ""]
        if "environment" in edit:
            scene["environment"] = edit["environment"]
        if "time" in edit:
            scene["time"] = edit["time"]
        if "weather" in edit:
            if edit["weather"] == "none":
                scene.pop("weather", None)
            else:
                scene["weather"] = edit["weather"]
        after = (scene.get("environment"), scene.get("time", "day"), scene.get("weather") or "none")
        if after != before and "sounds" in scene:
            written = [s for s in scene["sounds"] if not s.get("auto")]
            scene["sounds"] = written + story.scene_sounds(*after, scene["duration"],
                                                           {s["name"] for s in written})
        if edit.get("mood", "auto") != "auto":
            scene["mood"] = edit["mood"]
        shot = edit.get("shot", "auto")
        if shot != "auto":
            scene["shots"] = [] if shot == "wide" else [{"at": 0, "shot": shot}]
        if shot in ("medium", "closeup"):
            bubbles = [o for o in scene["objects"] if o.get("type") == "bubble"]
            scene["objects"] = [o for o in scene["objects"] if o.get("type") != "bubble"]
            scene["captions"] = scene.get("captions", []) + [
                {"start": b.get("show", 0), "end": b.get("hide", scene["duration"]), "text": b["text"]}
                for b in bubbles]
    return result


def thumbnail(config: dict, index: int, width: int = 480):
    """A still from the first spoken line of a scene (its middle if silent)."""
    scene = config["scenes"][index]
    size = (config["width"], config["height"])
    spans = [(c.get("start", 0), c.get("end", scene["duration"])) for c in scene.get("captions", [])]
    spans += [(o.get("show", 0), o.get("hide", scene["duration"]))
              for o in scene.get("objects", []) if o.get("type") == "bubble"]
    start, end = min(spans) if spans else (0, scene["duration"])
    frame = render.render_frame(config, scene, size, (float(start) + float(end)) / 2)
    frame.thumbnail((width, width))
    return frame.convert("RGB")


def new_project(st, config: dict, filename: str) -> None:
    project_store.validate_config(config)
    number = st.session_state.get("project_number", 0) + 1
    st.session_state["project_number"] = number
    work = tempfile.mkdtemp(prefix="bangla_project_")
    st.session_state["project"] = {"id": number, "config": config, "filename": filename,
                                   "work": work, "asset_base_dir": str(Path.cwd())}
    st.session_state.pop("video", None)


def asset_panel(st, project: dict) -> None:
    """Show media health, package local assets, and relink missing files."""
    base_dir = project.get("asset_base_dir", str(Path.cwd()))
    report = asset_manager.inspect_assets(project["config"], base_dir)
    st.subheader("মিডিয়া ও অ্যাসেট")
    st.caption(
        f"পাওয়া গেছে: {len(report['available'])} · "
        f"পাওয়া যায়নি: {len(report['missing'])} · "
        f"অনলাইন রেফারেন্স: {len(report['remote'])}"
    )
    for item in report["missing"]:
        st.warning(f"{item['label']}: {item['path']} — ফাইলটি রিলিংক করুন।")
        safe_key = str(abs(hash(item["label"])))
        with st.form(f"relink_{project['id']}_{safe_key}"):
            uploaded = st.file_uploader("সঠিক মিডিয়া ফাইল নির্বাচন করুন", key=f"relink_file_{project['id']}_{safe_key}")
            submitted = st.form_submit_button("মিডিয়া রিলিংক করুন", disabled=uploaded is None)
        if submitted and uploaded is not None:
            import hashlib
            import re
            data = uploaded.getvalue()
            digest = hashlib.sha256(data).hexdigest()[:16]
            safe_name = re.sub(r"[^A-Za-z0-9._-]+", "_", uploaded.name).strip("._-")[:80] or "asset"
            asset_dir = Path(project["work"]) / "assets"
            asset_dir.mkdir(parents=True, exist_ok=True)
            target = asset_dir / f"{digest}_{safe_name}"
            target.write_bytes(data)
            if asset_manager.relink_reference(project["config"], item["label"], target):
                project["asset_base_dir"] = project["work"]
                st.success(f"{item['label']} মিডিয়া রিলিংক হয়েছে।")
                st.rerun()
    if not report["missing"]:
        try:
            bundle = asset_manager.create_bundle(project["config"], project["filename"], base_dir)
            bundle_name = project_store.safe_project_filename(project["filename"])[:-5] + ".zip"
            st.download_button("সম্পূর্ণ প্রজেক্ট + মিডিয়া ডাউনলোড (.zip)", bundle, file_name=bundle_name, mime="application/zip", key=f"bundle_{project['id']}")
        except ValueError as exc:
            st.warning(f"সম্পূর্ণ bundle তৈরি করা যায়নি: {exc}")
    else:
        st.info("সব অনুপস্থিত মিডিয়া রিলিংক করার পর সম্পূর্ণ প্রজেক্ট ZIP ডাউনলোড করা যাবে।")


def project_panel(st, project: dict) -> None:
    """Save/open project JSON or a portable ZIP bundle with its media."""
    with st.expander("প্রজেক্ট সংরক্ষণ / খুলুন", expanded=False):
        payload = project_store.dumps(project["config"], project["filename"])
        download_name = project_store.safe_project_filename(project["filename"])
        st.download_button("শুধু প্রজেক্ট JSON সেভ করুন", payload, file_name=download_name, mime="application/json", key=f"save_project_{project['id']}")
        with st.form(f"open_project_form_{project['id']}"):
            uploaded = st.file_uploader("আগের প্রজেক্ট JSON অথবা সম্পূর্ণ ZIP খুলুন", type=["json", "zip"], key=f"open_project_file_{project['id']}")
            opened = st.form_submit_button("প্রজেক্ট লোড করুন", disabled=uploaded is None)
        if opened and uploaded is not None:
            try:
                if uploaded.name.lower().endswith(".zip"):
                    work = tempfile.mkdtemp(prefix="bangla_project_bundle_")
                    config, filename = asset_manager.load_bundle(uploaded.getvalue(), work)
                    new_project(st, config, filename)
                    project = st.session_state["project"]
                    project["work"] = work
                    project["asset_base_dir"] = work
                else:
                    config, filename = project_store.loads(uploaded.getvalue())
                    new_project(st, config, filename)
                st.success("প্রজেক্ট লোড হয়েছে। মিডিয়া স্ট্যাটাস নিচে দেখুন।")
                st.rerun()
            except ValueError as exc:
                st.error(f"প্রজেক্ট খোলা যায়নি: {exc}")
        asset_panel(st, project)


def render_timeline(st, config: dict) -> None:
    """Render a proportional scene-level timeline with cumulative timecodes."""
    segments = project_store.timeline_segments(config)
    st.subheader("টাইমলাইন")
    st.caption(f"মোট সময়: {segments[-1]['end']:.1f} সেকেন্ড · {len(segments)}টি দৃশ্য")
    columns = st.columns([max(0.5, item["duration"]) for item in segments])
    for column, item in zip(columns, segments):
        with column:
            with st.container(border=True):
                st.markdown(f"**দৃশ্য {item['index'] + 1}**")
                st.caption(f"{item['start']:.1f}s — {item['end']:.1f}s")
                st.caption(item["label"])


def show(st, render_video) -> None:
    """Scene-by-scene preview with a scene timeline, project save/open and render."""
    project = st.session_state.get("project")
    if not project:
        return
    base = project["config"]
    project_panel(st, project)
    render_timeline(st, base)
    st.subheader("প্রিভিউ ও সিন এডিটর")
    edits = []
    for i, scene in enumerate(base["scenes"]):
        key = f"p{project['id']}_s{i}"
        with st.expander(f"দৃশ্য {i + 1} · {float(scene['duration']):.1f} সেকেন্ড", expanded=i == 0):
            picture, controls = st.columns([3, 2])
            with controls:
                edit = {
                    "environment": st.selectbox("ব্যাকগ্রাউন্ড", ENVIRONMENTS,
                                                ENVIRONMENTS.index(scene.get("environment", "park")), key=key + "env"),
                    "time": st.selectbox("সময়", list(TIMES), list(TIMES).index(scene.get("time", "day")),
                                         key=key + "time"),
                }
                weathers = ["none", *WEATHER]
                edit["weather"] = st.selectbox("আবহাওয়া", weathers, weathers.index(scene.get("weather") or "none"),
                                               key=key + "weather")
                edit["shot"] = st.selectbox("ক্যামেরা", SHOTS, key=key + "shot",
                                            help="auto মানে স্ক্রিপ্টে যেমন আছে")
                edit["mood"] = st.selectbox("মিউজিক", ["auto", "none", *sfx.MOODS], key=key + "mood",
                                            help="auto মানে যেমন আছে")
                edit["texts"] = {
                    (name, j): st.text_input(f"লাইন {n + 1}", text, key=f"{key}_{name}{j}")
                    for n, (name, j, text) in enumerate(text_items(scene))}
            edits.append(edit)
            with picture:
                st.image(thumbnail(apply_edits(base, edits), i), width="content")

    config = apply_edits(base, edits)
    if st.button("ভিডিও তৈরি করুন", type="primary", key="render_button"):
        output = Path(project["work"]) / "video.mp4"
        try:
            render.validate(config)
            with st.spinner("ভিডিও render হচ্ছে..."):
                render_video(config, str(output))
            st.session_state["video"] = (project["id"], str(output), json.dumps(config, sort_keys=True))
        except FileNotFoundError as exc:
            st.error(f"{exc}\nFFmpeg ও FFprobe ইনস্টল করে PATH-এ যোগ করুন।")
        except subprocess.CalledProcessError as exc:
            st.error(f"Render ব্যর্থ হয়েছে: {exc}")
        except ValueError as exc:
            st.error(str(exc))
    video = st.session_state.get("video")
    if video and video[0] == project["id"]:
        if video[2] != json.dumps(config, sort_keys=True):
            st.info("এডিট বদলেছে। নতুন ভিডিও পেতে আবার তৈরি করুন।")
        path = Path(video[1])
        st.video(str(path))
        st.download_button("MP4 ডাউনলোড করুন", path.read_bytes(), file_name=project["filename"], mime="video/mp4")
    with st.expander("scene JSON দেখুন"):
        st.code(json.dumps(config, ensure_ascii=False, indent=2), language="json")
