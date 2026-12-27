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
