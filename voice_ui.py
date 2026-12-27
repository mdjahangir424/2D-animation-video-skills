"""Streamlit controls for enrolling and managing a private ElevenLabs voice."""
from __future__ import annotations

import os
import tempfile
from pathlib import Path

import tts
import voice_profile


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
            st.success(f"নিজস্ব ভয়েস সক্রিয়: {status['name']} ({status['voice_id_hint']})")
        else:
            st.info("এখনো ব্যক্তিগত ভয়েস যুক্ত করা হয়নি।")

        api_key = st.text_input(
            "ElevenLabs API Key",
            type="password",
            key="personal_voice_api_key",
            help="শুধু এই অ্যাপ সেশনে ব্যবহার হবে; কোনো ফাইলে লেখা হবে না।",
        )
        if api_key.strip():
            os.environ["ELEVENLABS_API_KEY"] = api_key.strip()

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
                result = voice_profile.enroll(temp_path, voice_name.strip(), confirmed=True)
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
                    tts.synthesize(test_text.strip(), None, output)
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
                path = tts.profile_path()
                path.unlink(missing_ok=True)
                st.success("এই ডিভাইসের ব্যক্তিগত ভয়েস প্রোফাইল সরানো হয়েছে।")
                st.info("এতে ElevenLabs অ্যাকাউন্ট থেকে ক্লোন করা ভয়েস মুছে যায় না।")
            except OSError as exc:
                st.error(f"প্রোফাইল সরানো যায়নি: {exc}")
