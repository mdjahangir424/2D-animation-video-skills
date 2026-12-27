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
import audio_qa
import audio_mastering
import audio_intelligence
import audio_timeline
import project_store
import render
import sfx
import story
import timeline_editor
import timeline_studio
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



def render_timeline(st, project: dict, config: dict) -> dict:
    """Interactive multi-track timeline with drag/resize, zoom, track states and history."""
    import streamlit.components.v1 as components
    timeline = timeline_editor.build_tracks(config)
    st.subheader("Advanced Multi-track Timeline Studio")
    st.caption(f"মোট সময়: {timeline['duration']:.1f} সেকেন্ড · {len(timeline['clips'])}টি ক্লিপ")
    with st.expander("NG-19 Professional Audio Mixing & Mastering", expanded=False):
        try:
            mastering = audio_mastering.normalize_settings(config.get("audio_mastering"))
            preset = st.selectbox("Mastering Preset", list(audio_mastering.PRESETS),
                index=list(audio_mastering.PRESETS).index(mastering["preset"]),
                format_func=lambda value: value.replace("_", " ").title(),
                key=f"ng19_{project['id']}_preset")
            if preset != mastering["preset"]:
                mastering.update(audio_mastering.PRESETS[preset])
                mastering["preset"] = preset
            mastering["master_volume"] = st.slider("Master Volume", 0.0, 2.0,
                float(mastering["master_volume"]), 0.05, key=f"ng19_{project['id']}_master")
            mastering["sfx_bus_volume"] = st.slider("SFX Bus Volume", 0.0, 2.0,
                float(mastering["sfx_bus_volume"]), 0.05, key=f"ng19_{project['id']}_sfx_bus")
            mastering["target_lufs"] = st.slider("Target Loudness (LUFS)", -24.0, -9.0,
                float(mastering["target_lufs"]), 0.5, key=f"ng19_{project['id']}_lufs")
            mastering["true_peak_dbfs"] = st.slider("True Peak Ceiling (dBFS)", -9.0, -0.1,
                float(mastering["true_peak_dbfs"]), 0.1, key=f"ng19_{project['id']}_peak")
            mastering["ducking_enabled"] = st.checkbox("Enable Voice Ducking",
                value=mastering["ducking_enabled"], key=f"ng19_{project['id']}_duck")
            mastering["ducking_threshold"] = st.slider("Ducking Threshold", 0.0001, 0.5,
                float(mastering["ducking_threshold"]), 0.005, format="%.4f",
                key=f"ng19_{project['id']}_threshold")
            mastering["ducking_ratio"] = st.slider("Ducking Ratio", 1.0, 20.0,
                float(mastering["ducking_ratio"]), 0.5, key=f"ng19_{project['id']}_ratio")
            mastering["ducking_attack_ms"] = st.slider("Ducking Attack (ms)", 1.0, 1000.0,
                float(mastering["ducking_attack_ms"]), 1.0, key=f"ng19_{project['id']}_attack")
            mastering["ducking_release_ms"] = st.slider("Ducking Release (ms)", 10.0, 5000.0,
                float(mastering["ducking_release_ms"]), 10.0, key=f"ng19_{project['id']}_release")
            config["audio_mastering"] = audio_mastering.normalize_settings(mastering)
            readiness = audio_mastering.pre_export_report(config)
            st.caption("Export readiness · " + ", ".join(readiness["tracks"] or ["No audio tracks"]))
            for warning in readiness["warnings"]:
                st.warning(warning)
            for error in readiness["errors"]:
                st.error(error)
        except (ValueError, TypeError) as exc:
            st.error(f"Mastering settings: {exc}")
    with st.expander("NG-20 Professional Audio Intelligence", expanded=False):
        try:
            intelligence = audio_intelligence.normalize_settings(config.get("audio_intelligence"))
            intelligence["enabled"] = st.checkbox("Enable Audio Intelligence",
                value=intelligence["enabled"], key=f"ng20_{project['id']}_enabled")
            intelligence["dialogue_clarity"] = st.checkbox("Dialogue Clarity Enhancement",
                value=intelligence["dialogue_clarity"], key=f"ng20_{project['id']}_clarity")
            intelligence["dialogue_highpass_hz"] = st.slider("Dialogue High-pass (Hz)", 40.0, 180.0,
                float(intelligence["dialogue_highpass_hz"]), 5.0, key=f"ng20_{project['id']}_highpass")
            intelligence["dialogue_presence_db"] = st.slider("Dialogue Presence EQ (dB)", -3.0, 6.0,
                float(intelligence["dialogue_presence_db"]), 0.5, key=f"ng20_{project['id']}_presence")
            intelligence["noise_reduction"] = st.checkbox("Spectral Noise Reduction (audition carefully)",
                value=intelligence["noise_reduction"], key=f"ng20_{project['id']}_denoise")
            intelligence["noise_reduction_strength"] = st.slider("Noise Reduction Strength (dB)", 0.0, 30.0,
                float(intelligence["noise_reduction_strength"]), 1.0, key=f"ng20_{project['id']}_denoise_strength")
            intelligence["scene_aware_music"] = st.checkbox("Scene-aware Music Intensity",
                value=intelligence["scene_aware_music"], key=f"ng20_{project['id']}_scene_music")
            intelligence["music_transition_seconds"] = st.slider("Music Scene Transition (seconds)", 0.0, 5.0,
                float(intelligence["music_transition_seconds"]), 0.1, key=f"ng20_{project['id']}_transition")
            config["audio_intelligence"] = audio_intelligence.normalize_settings(intelligence)
            analysis = audio_intelligence.analyze_audio_balance(config)
            st.caption("Analysis engine: deterministic signal heuristics (not a trained AI model).")
            for finding in analysis["findings"]:
                message = finding["message"] + " — " + finding["recommendation"]
                if finding["level"] == "review":
                    st.warning(message)
                else:
                    st.info(message)
            recommendation = audio_intelligence.mastering_recommendation(config)
            st.caption("Mastering review: " + recommendation["status"].replace("_", " "))
            st.caption(recommendation["note"])
        except (ValueError, TypeError) as exc:
            st.error(f"Audio Intelligence settings: {exc}")

    from pathlib import Path
    for track_name, key, label in (("Voice", "audio", "ভয়েস"), ("Music", "music", "মিউজিক")):
        media = config.get(key)
        if media:
            current = float(config.get("voice_volume" if key == "audio" else "music_volume", 1.0 if key == "audio" else 0.18))
            gain = st.slider(f"{label} Volume", 0.0, 2.0, current, 0.05, key=f"timeline_gain_{project['id']}_{key}")
            if abs(gain-current)>1e-6:
                config = timeline_editor.set_track_volume(config, track_name, gain)
            settings = dict((config.get("audio_timeline") or {}).get(track_name.lower(), {}))
            with st.expander(f"{label} Advanced Audio Controls", expanded=False):
                duration = max(0.1, float(timeline["duration"]))
                trim_start = st.number_input("Trim start (seconds)", min_value=0.0,
                    max_value=duration, value=min(duration, float(settings.get("trim_start", 0))),
                    step=0.1, key=f"ng17_{project['id']}_{track_name}_trim_start")
                trim_end = st.number_input("Trim end (seconds)", min_value=0.1,
                    max_value=duration, value=min(duration, float(settings.get("trim_end") or duration)),
                    step=0.1, key=f"ng17_{project['id']}_{track_name}_trim_end")
                fade_in = st.number_input("Fade in (seconds)", min_value=0.0,
                    max_value=duration, value=float(settings.get("fade_in", 0)),
                    step=0.1, key=f"ng17_{project['id']}_{track_name}_fade_in")
                fade_out = st.number_input("Fade out (seconds)", min_value=0.0,
                    max_value=duration, value=float(settings.get("fade_out", 0)),
                    step=0.1, key=f"ng17_{project['id']}_{track_name}_fade_out")
                automation_text = st.text_area("Volume automation keyframes (JSON)",
                    value=json.dumps(settings.get("automation", []), ensure_ascii=False),
                    help='উদাহরণ: [{"at":0,"gain":0.5},{"at":5,"gain":1.0}]',
                    key=f"ng17_{project['id']}_{track_name}_automation")
                try:
                    automation = json.loads(automation_text or "[]")
                    normalized = audio_timeline.normalize_track({
                        "trim_start": trim_start, "trim_end": trim_end,
                        "fade_in": fade_in, "fade_out": fade_out,
                        "automation": automation,
                    }, duration)
                    config.setdefault("audio_timeline", {})[track_name.lower()] = normalized
                except (ValueError, TypeError, json.JSONDecodeError) as exc:
                    st.error(f"Audio settings: {exc}")
            try:
                media_path=Path(media)
                if not media_path.is_file(): media_path=Path(project.get("asset_base_dir","."))/media
                if media_path.is_file():
                    samples=timeline_editor.waveform_samples(str(media_path),120)
                    if samples:
                        st.caption(f"{label} waveform · RMS preview")
                        st.bar_chart({"RMS":samples},height=85)
            except (OSError,subprocess.CalledProcessError,ValueError):
                st.caption(f"{label} waveform তৈরি করা যায়নি।")

    # Per-clip SFX controls and a live gain-curve preview.
    for scene_index, scene in enumerate(config.get("scenes", [])):
        for sound_index, sound in enumerate(scene.get("sounds", [])):
            if not isinstance(sound, dict):
                continue
            default_sfx_duration = (scene.get("duration", 1) - float(sound.get("at", 0))
                                    if sound.get("name") in sfx.AMBIENT
                                    else sfx.LENGTHS.get(sound.get("name"), 3.0))
            sound_duration = max(0.1, float(sound.get("duration") or default_sfx_duration))
            sound_key = f"ng18_{project['id']}_{scene_index}_{sound_index}"
            with st.expander(f"SFX · Scene {scene_index + 1} · {sound.get('name', 'Sound effect')}", expanded=False):
                defaults = audio_timeline.normalize_sfx_event(sound, sound_duration)
                sfx_volume = st.slider("SFX Volume", 0.0, 2.0, defaults["volume"], 0.05,
                    key=sound_key + "_volume")
                fade_in = st.number_input("SFX Fade in (seconds)", min_value=0.0,
                    max_value=sound_duration, value=defaults["fade_in"], step=0.05,
                    key=sound_key + "_fade_in")
                fade_out = st.number_input("SFX Fade out (seconds)", min_value=0.0,
                    max_value=sound_duration, value=defaults["fade_out"], step=0.05,
                    key=sound_key + "_fade_out")
                automation_text = st.text_area("SFX Gain Keyframes (JSON)",
                    value=json.dumps(defaults["automation"], ensure_ascii=False),
                    help='Gain multiplier: [{"at":0,"gain":0.2},{"at":1,"gain":1.0}]',
                    key=sound_key + "_automation")
                try:
                    keyframes = json.loads(automation_text or "[]")
                    normalized_sfx = audio_timeline.normalize_sfx_event({
                        "volume": sfx_volume, "fade_in": fade_in,
                        "fade_out": fade_out, "automation": keyframes,
                    }, sound_duration)
                    sound.update(normalized_sfx)
                    curve = audio_timeline.curve_preview(normalized_sfx["automation"], sound_duration)
                    st.caption("Automation curve preview · keyframes are linearly interpolated")
                    st.line_chart({"Gain": [point["gain"] for point in curve]}, height=110)
                except (ValueError, TypeError, json.JSONDecodeError) as exc:
                    st.error(f"SFX settings: {exc}")

    key=f"ng16_{project['id']}"
    state_key=key+"_track_state"
    history_key=key+"_history"
    st.session_state.setdefault(state_key,{})
    st.session_state.setdefault(history_key,{"past":[],"future":[]})
    try:
        component_dir=Path(__file__).parent/"timeline_component"
        component=components.declare_component("ng16_timeline_"+str(project["id"]),path=str(component_dir))
        event=component(
            tracks=timeline["tracks"],duration=timeline["duration"],
            trackState=st.session_state[state_key],
            canUndo=bool(st.session_state[history_key]["past"]),
            canRedo=bool(st.session_state[history_key]["future"]),
            key=key,height=560,default=None,
        )
    except Exception as exc:
        st.warning(f"ইন্টারেক্টিভ টাইমলাইন লোড করা যায়নি: {exc}")
        event=None
    if isinstance(event,dict) and event.get("eventId") != st.session_state.get(key+"_last_event"):
        st.session_state[key+"_last_event"] = event.get("eventId")
        try:
            if event.get("type")=="gesture":
                before=copy.deepcopy(config)
                updated=timeline_editor.edit_clip(config,event["clipId"],event["start"],event["end"])
                st.session_state[history_key]=timeline_studio.history_push(st.session_state[history_key],before)
                project["config"]=updated
                st.rerun()
            elif event.get("type")=="track":
                st.session_state[state_key]=timeline_studio.set_track_state(
                    st.session_state[state_key],event["track"],
                    locked=event.get("locked"),muted=event.get("muted"))
                st.rerun()
            elif event.get("type")=="undo":
                updated,hist=timeline_studio.history_undo(st.session_state[history_key],config)
                st.session_state[history_key]=hist;project["config"]=updated;st.rerun()
            elif event.get("type")=="redo":
                updated,hist=timeline_studio.history_redo(st.session_state[history_key],config)
                st.session_state[history_key]=hist;project["config"]=updated;st.rerun()
        except (ValueError,KeyError,TypeError) as exc:
            st.error(f"টাইমলাইন পরিবর্তন করা যায়নি: {exc}")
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
            render_config = copy.deepcopy(config)
            muted = st.session_state.get(f"ng16_{project['id']}_track_state", {})
            if muted.get("Voice", {}).get("muted"):
                render_config["voice_volume"] = 0.0
            if muted.get("Music", {}).get("muted"):
                render_config["music_volume"] = 0.0
            if muted.get("SFX", {}).get("muted"):
                for scene in render_config.get("scenes", []):
                    scene["sounds"] = []
            if muted.get("Dialogue", {}).get("muted"):
                for scene in render_config.get("scenes", []):
                    scene["captions"] = []
            render.validate(render_config)
            with st.spinner("ভিডিও render হচ্ছে..."):
                render_video(render_config, str(output))
            sync_report = audio_qa.audit_av_sync(output)
            st.session_state[f"ng18_sync_{project['id']}"] = sync_report
            mastering_report = audio_qa.audit_audio(output)
            st.session_state[f"ng19_audio_{project['id']}"] = mastering_report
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
        sync_report = st.session_state.get(f"ng18_sync_{project['id']}")
        audio_report = st.session_state.get(f"ng19_audio_{project['id']}")
        if audio_report:
            measurements = audio_report.get("measurements", {})
            st.caption("Audio Mastering QA · " + ", ".join(
                f"{label}: {measurements.get(key)}" for label, key in (
                    ("LUFS", "integrated_loudness_lufs"),
                    ("True Peak dBFS", "true_peak_dbfs"),
                    ("Sample Peak dBFS", "sample_peak_dbfs"))))
            for warning in audio_report.get("warnings", []):
                st.warning(warning)
            for error in audio_report.get("errors", []):
                st.error(error)
        if sync_report:
            if sync_report["passed"]:
                st.success(f"A/V Sync QA PASS · offset {sync_report['start_offset_seconds']:.3f}s · drift {sync_report['duration_drift_seconds']:.3f}s")
            else:
                st.warning("A/V Sync QA: " + " ".join(sync_report["errors"]))
        st.download_button("MP4 ডাউনলোড করুন", path.read_bytes(), file_name=project["filename"], mime="video/mp4")
    with st.expander("scene JSON দেখুন"):
        st.code(json.dumps(config, ensure_ascii=False, indent=2), language="json")
