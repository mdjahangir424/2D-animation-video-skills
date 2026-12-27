import voice_acting


def test_emotion_tags_are_only_added_for_eleven_v3():
    assert voice_acting.elevenlabs_text("আমি খুব খুশি।", "happy", "eleven_v3") == "[excited] আমি খুব খুশি।"
    assert voice_acting.elevenlabs_text("আমি ভয় পেয়েছি।", "surprised", "eleven_v3") == "[surprised] আমি ভয় পেয়েছি।"
    assert voice_acting.elevenlabs_text("স্বাভাবিক কথা।", "neutral", "eleven_v3") == "স্বাভাবিক কথা।"
    assert voice_acting.elevenlabs_text("Hello", "happy", "eleven_multilingual_v2") == "Hello"


def test_unknown_emotion_falls_back_to_neutral():
    assert voice_acting.normalize_emotion("unknown") == "neutral"
    assert voice_acting.edge_prosody("unknown") == voice_acting.edge_prosody("neutral")


def test_edge_prosody_is_bounded_and_deterministic():
    assert voice_acting.edge_prosody("happy") == ("+8%", "+2Hz")
    assert voice_acting.edge_prosody("sad") == ("-12%", "-4Hz")


def test_story_passes_each_dialogue_emotion_to_voice_router(monkeypatch, tmp_path):
    import story

    script = (
        "রাহিম = boy\n"
        "বর্ণনা: গ্রামের সকাল।\n"
        "রাহিম (happy): আজ খুব ভালো লাগছে!\n"
        "রাহিম (sad): আমার মন খারাপ।\n"
    )
    routed = []

    def route(line, preset, path, speaker, emotion):
        routed.append((line, speaker, emotion))
        path.write_bytes(b"mock-audio")
        return path

    monkeypatch.setattr(story, "_length", lambda path: 1.0)

    def fake_ffmpeg(command, **kwargs):
        with open(command[-1], "wb") as audio:
            audio.write(b"mixed-audio")
        return type("Result", (), {"returncode": 0})()

    monkeypatch.setattr(story.subprocess, "run", fake_ffmpeg)
    monkeypatch.setattr(story.render, "validate", lambda config: None)
    story.build(script, base=tmp_path, workdir=tmp_path, voice_for_beat=route)

    assert routed == [
        ("গ্রামের সকাল।", None, "neutral"),
        ("আজ খুব ভালো লাগছে!", "রাহিম", "happy"),
        ("আমার মন খারাপ।", "রাহিম", "sad"),
    ]
