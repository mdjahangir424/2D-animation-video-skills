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
import timeline_editor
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


def render_timeline(st, project: dict, config: dict) -> dict:
    """Render synchronized visual lanes, waveforms and clip-level controls."""
    import html
    timeline = timeline_editor.build_tracks(config)
    st.subheader("মাল্টি-ট্র্যাক টাইমলাইন")
    st.caption(
        f"মোট সময়: {timeline['duration']:.1f} সেকেন্ড · "
        f"{len(timeline['clips'])}টি ক্লিপ · সময় সেকেন্ডে"
    )
    duration = max(timeline["duration"], 0.001)
    for track_name, clips in timeline["tracks"].items():
        with st.container(border=True):
            st.markdown(f"**{track_name}**")
            if not clips:
                st.caption("কোনো ক্লিপ নেই")
                continue
            for clip in clips:
                left = max(0.0, clip["start"] / duration * 100)
                width = max(0.8, clip["duration"] / duration * 100)
                label = html.escape(clip["label"])
                st.markdown(
                    f'<div style="height:25px;background:linear-gradient(90deg,'
                    f'#2563eb {left:.2f}%,#2563eb {min(100,left+width):.2f}%,'
                    f'transparent {min(100,left+width):.2f}%);border-radius:5px;'
                    f'padding:3px 7px;margin:3px 0;overflow:hidden;white-space:nowrap;'
                    f'font-size:12px" title="{label}">'
                    f'{label} · {clip["start"]:.2f}–{clip["end"]:.2f}s</div>',
                    unsafe_allow_html=True,
                )
    for track_name, key, label in (
        ("Voice", "audio", "ভয়েস"),
        ("Music", "music", "মিউজিক"),
    ):
        media = config.get(key)
        if media:
            current = float(config.get("voice_volume" if key == "audio" else "music_volume",
                                       1.0 if key == "audio" else 0.18))
            gain = st.slider(
                f"{label} Volume", min_value=0.0, max_value=2.0, value=current,
                step=0.05, key=f"timeline_gain_{project['id']}_{key}",
                help="0 = নীরব, 1 = মূল ভলিউম, 2 = দ্বিগুণ gain।",
            )
            if abs(gain - current) > 1e-6:
                config = timeline_editor.set_track_volume(config, track_name, gain)
            try:
                media_path = Path(media)
                if not media_path.is_file():
                    media_path = Path(project.get("asset_base_dir", ".")) / media
                if media_path.is_file():
                    samples = timeline_editor.waveform_samples(str(media_path), 120)
                    if samples:
                        st.caption(f"{label} waveform · RMS preview")
                        st.bar_chart({"RMS": samples}, height=85)
            except (OSError, subprocess.CalledProcessError, ValueError):
                st.caption(f"{label} waveform এই ফাইলে তৈরি করা যায়নি।")

    editable = [clip for clip in timeline["clips"] if clip["editable"]]
    if not editable:
        st.info("এই প্রজেক্টে Dialogue বা SFX ক্লিপ নেই।")
        return config
    labels = {
        clip["id"]: f'{clip["track"]} · Scene {clip["scene"]} · {clip["label"][:42]} '
                    f'({clip["start"]:.2f}–{clip["end"]:.2f}s)'
        for clip in editable
    }
    with st.expander("ক্লিপ Edit / Split / Duplicate / Delete", expanded=False):
        selected = st.selectbox(
            "ক্লিপ নির্বাচন করুন", [clip["id"] for clip in editable],
            format_func=lambda value: labels[value],
            key=f"timeline_clip_{project['id']}",
        )
        clip = next(item for item in editable if item["id"] == selected)
        action = st.selectbox(
            "অ্যাকশন", ["Move / Trim", "Split", "Duplicate", "Delete"],
            key=f"timeline_action_{project['id']}",
        )
        if action == "Move / Trim":
            left, right = st.columns(2)
            with left:
                start = st.number_input(
                    "শুরু (সেকেন্ড)", min_value=0.0, max_value=float(timeline["duration"]),
                    value=float(clip["start"]), step=0.1, format="%.3f",
                    key=f"timeline_start_{project['id']}_{selected}",
                )
            with right:
                end = st.number_input(
                    "শেষ (সেকেন্ড)", min_value=0.0, max_value=float(timeline["duration"]),
                    value=float(clip["end"]), step=0.1, format="%.3f",
                    key=f"timeline_end_{project['id']}_{selected}",
                )
        elif action == "Split":
            split_at = st.number_input(
                "যেখানে Split করবেন (সেকেন্ড)", min_value=float(clip["start"] + 0.001),
                max_value=float(clip["end"] - 0.001),
                value=float((clip["start"] + clip["end"]) / 2), step=0.1,
                key=f"timeline_split_{project['id']}_{selected}",
            )
        submitted = st.button(
            "প্রয়োগ করুন", key=f"timeline_apply_{project['id']}",
            type="primary",
        )
        if submitted:
            try:
                if action == "Move / Trim":
                    updated = timeline_editor.edit_clip(config, selected, start, end)
                elif action == "Split":
                    updated = timeline_editor.split_clip(config, selected, split_at)
                elif action == "Duplicate":
                    updated = timeline_editor.duplicate_clip(config, selected)
                else:
                    updated = timeline_editor.delete_clip(config, selected)
                project["config"] = updated
                st.success("টাইমলাইন পরিবর্তন সংরক্ষিত হয়েছে।")
                st.rerun()
            except ValueError as exc:
                st.error(str(exc))
    return config


def show(st, render_video) -> None:
    """Scene-by-scene preview with a scene timeline, project save/open and render."""
    project = st.session_state.get("project")
    if not project:
        return
    base = project["config"]
    project_panel(st, project)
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
    config = render_timeline(st, project, config)
    project["config"] = config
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
