"""Streamlit controls for enrolling and managing a private ElevenLabs voice."""
from __future__ import annotations

import tempfile
from pathlib import Path

import tts
import voice_profile
import voice_profiles


def get_profile_status() -> dict:
    """Return safe profile metadata without exposing credentials or the full voice ID."""
    try:
        profile = tts.load_profile()
    except tts.VoiceError as exc:
        return {"configured": False, "error": str(exc)}
    if not profile:
        return {"configured": False, "error": None}
    voice_id = str(profile.get("voice_id", ""))
    return {
        "configured": True,
        "name": profile.get("voice_name") or "Personal voice",
        "voice_id_hint": f"••••{voice_id[-4:]}" if voice_id else "Unavailable",
        "error": None,
    }


def render_voice_settings(st) -> None:
    """Render enrollment, test, and removal controls inside the Streamlit app."""
    import tts

    with st.expander("🎙️ নিজের ভয়েস সেটিংস", expanded=False):
        st.caption(
            "নিজের ভয়েস যুক্ত করুন, নমুনা শুনে পরীক্ষা করুন এবং প্রয়োজনে প্রোফাইল সরান। "
            "API key বা অডিও নমুনা GitHub-এ সংরক্ষণ করা হয় না।"
        )
        status = get_profile_status()
        if status["error"]:
            st.error(f"ভয়েস প্রোফাইল পড়া যায়নি: {status['error']}")
        elif status["configured"]:
            st.success(f"সক্রিয় ভয়েস: {status['name']} ({status['voice_id_hint']})")
        else:
            st.info("এখনো ব্যক্তিগত ভয়েস যুক্ত করা হয়নি।")

        profiles = voice_profiles.list_profiles()
        if profiles:
            labels = {p["voice_id"]: f"{p['name']} ({p['voice_id_hint']})" for p in profiles}
            active_id = next((p["voice_id"] for p in profiles if p["active"]), profiles[0]["voice_id"])
            selected_id = st.selectbox(
                "সংরক্ষিত ভয়েস প্রোফাইল", options=list(labels),
                index=list(labels).index(active_id), format_func=lambda value: labels[value],
                key="personal_voice_profile_select",
            )
            if selected_id != active_id and st.button("নির্বাচিত ভয়েস সক্রিয় করুন", key="personal_voice_activate"):
                try:
                    voice_profiles.activate_profile(selected_id)
                    st.success("নির্বাচিত ভয়েস সক্রিয় হয়েছে।")
                    st.rerun()
                except Exception as exc:
                    st.error(f"ভয়েস পরিবর্তন করা যায়নি: {exc}")

        st.divider()
        st.markdown("**চরিত্র অনুযায়ী ভয়েস নির্ধারণ**")
        st.caption("স্ক্রিপ্টে cast-এর নাম যেভাবে লেখা আছে, ঠিক সেই নাম দিন। Narrator-এর জন্য narrator লিখুন।")
        assignment_profiles = voice_profiles.list_profiles()
        if assignment_profiles:
            assignment_labels = {"": "সক্রিয় ডিফল্ট ভয়েস"}
            assignment_labels.update({
                p["voice_id"]: f"{p['name']} ({p['voice_id_hint']})"
                for p in assignment_profiles
            })
            speaker_name = st.text_input(
                "চরিত্রের নাম / narrator",
                key="personal_voice_assignment_speaker",
                placeholder="যেমন: রহিম অথবা narrator",
            )
            existing_assignments = voice_profiles.list_assignments()
            current_voice = existing_assignments.get(speaker_name.strip(), "")
            selected_voice = st.selectbox(
                "এই চরিত্রের ভয়েস",
                options=list(assignment_labels),
                index=list(assignment_labels).index(current_voice) if current_voice in assignment_labels else 0,
                format_func=lambda value: assignment_labels[value],
                key="personal_voice_assignment_voice",
            )
            if st.button(
                "চরিত্রের ভয়েস সংরক্ষণ করুন",
                key="personal_voice_assignment_save",
                disabled=not speaker_name.strip(),
            ):
                try:
                    voice_profiles.assign_speaker(speaker_name.strip(), selected_voice or None)
                    st.success("চরিত্রের ভয়েস অ্যাসাইনমেন্ট সংরক্ষিত হয়েছে।")
                    st.rerun()
                except Exception as exc:
                    st.error(f"ভয়েস অ্যাসাইনমেন্ট সংরক্ষণ হয়নি: {exc}")
            if existing_assignments:
                st.caption("সংরক্ষিত অ্যাসাইনমেন্ট:")
                for assigned_speaker, assigned_id in sorted(existing_assignments.items()):
                    assigned = next((p for p in assignment_profiles if p["voice_id"] == assigned_id), None)
                    st.write(f"• {assigned_speaker}: {assigned['name'] if assigned else 'অজানা প্রোফাইল'}")
        else:
            st.info("চরিত্রভিত্তিক ভয়েস দিতে আগে অন্তত একটি Personal Voice Profile যুক্ত করুন।")

        api_key = st.text_input(
            "ElevenLabs API Key",
            type="password",
            key="personal_voice_api_key",
            help="শুধু এই অ্যাপ সেশনে ব্যবহার হবে; কোনো ফাইলে লেখা হবে না।",
        )
        st.markdown("**১. নিজের ভয়েস যুক্ত করুন**")
        voice_name = st.text_input(
            "ভয়েসের নাম", value="আমার বাংলা ভয়েস", key="personal_voice_name"
        )
        sample = st.file_uploader(
            "নিজের ভয়েস রেকর্ডিং নির্বাচন করুন",
            type=["mp3", "wav", "m4a", "ogg", "flac"],
            key="personal_voice_sample",
            help="একজনের পরিষ্কার কণ্ঠ, কম ব্যাকগ্রাউন্ড শব্দ এবং স্বাভাবিক কথার রেকর্ডিং ব্যবহার করুন।",
        )
        consent = st.checkbox(
            "আমি নিশ্চিত করছি, এই ভয়েসটি আমার নিজের এবং ElevenLabs-এ পাঠাতে সম্মত।",
            key="personal_voice_consent",
        )
        if st.button(
            "নিজস্ব ভয়েস এনরোল করুন",
            key="personal_voice_enroll",
            disabled=not (api_key.strip() and sample and voice_name.strip() and consent),
        ):
            temp_path = None
            try:
                suffix = Path(sample.name).suffix.lower() or ".mp3"
                with tempfile.NamedTemporaryFile(suffix=suffix, delete=False) as handle:
                    handle.write(sample.getvalue())
                    temp_path = Path(handle.name)
                result = voice_profile.enroll(temp_path, voice_name.strip(), confirmed=True, api_key=api_key.strip())
                st.success(f"ভয়েস যুক্ত হয়েছে: {result.get('voice_name', voice_name)}")
                st.info("এখন গল্প/সংলাপ তৈরির সময় অটো ভয়েস ব্যবহার করলে এই ভয়েস নেওয়া হবে।")
            except Exception as exc:
                st.error(f"ভয়েস এনরোল করা যায়নি: {exc}")
            finally:
                if temp_path:
                    temp_path.unlink(missing_ok=True)

        st.divider()
        st.markdown("**২. ভয়েস পরীক্ষা করুন**")
        test_text = st.text_area(
            "পরীক্ষার বাংলা বাক্য",
            value="আসসালামু আলাইকুম। এটি আমার নিজের বাংলা ভয়েসের একটি পরীক্ষা।",
            key="personal_voice_test_text",
            height=80,
        )
        if st.button(
            "ভয়েস টেস্ট তৈরি করুন",
            key="personal_voice_test",
            disabled=not (api_key.strip() and status["configured"] and test_text.strip()),
        ):
            try:
                with tempfile.TemporaryDirectory(prefix="voice_test_") as folder:
                    output = Path(folder) / "personal_voice_test.mp3"
                    tts.synthesize(test_text.strip(), None, output, api_key=api_key.strip())
                    st.audio(output.read_bytes(), format="audio/mp3")
            except Exception as exc:
                st.error(f"ভয়েস টেস্ট তৈরি হয়নি: {exc}")

        st.divider()
        st.markdown("**৩. ব্যক্তিগত ভয়েস সরান**")
        remove_confirm = st.checkbox(
            "আমি ব্যক্তিগত ভয়েস প্রোফাইল মুছে ফেলতে চাই",
            key="personal_voice_remove_confirm",
        )
        if st.button(
            "ভয়েস প্রোফাইল মুছুন",
            key="personal_voice_remove",
            disabled=not (status["configured"] and remove_confirm),
        ):
            try:
                voice_profiles.remove_profile()
                st.success("সক্রিয় ভয়েসটি স্থানীয় তালিকা থেকে সরানো হয়েছে।")
                st.info("অন্য সংরক্ষিত ভয়েস থাকলে সেটি সক্রিয় হয়েছে। ElevenLabs অ্যাকাউন্টের ক্লোন মুছে যায়নি।")
                st.rerun()
            except OSError as exc:
                st.error(f"প্রোফাইল সরানো যায়নি: {exc}")
