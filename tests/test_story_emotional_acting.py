import story


def test_emotional_performance_metadata_and_speaker_controls_are_compiled():
    scene = story.build(
        "রহিম = boy\nকরিম = man\n@ village\n"
        "রহিম: আমার খুব মন খারাপ।\nকরিম: আমি তোমার পাশে আছি।\n"
    )["scenes"][0]
    assert len(scene["emotional_performances"]) == 1
    event = scene["emotional_performances"][0]
    assert event["character"] == "রহিম"
    assert event["emotion"] == "sad"
    speaker = next(obj for obj in scene["objects"] if obj.get("name") == "রহিম")
    assert any(action.get("body_lean") == -0.045 for action in speaker["actions"])
    assert any(action.get("eye_open") is not None for action in speaker["actions"])


def test_explicit_neutral_keeps_speaker_performance_neutral():
    scene = story.build(
        "রহিম = boy\nকরিম = man\n@ village\n"
        "রহিম (neutral): আমার খুব মন খারাপ।\n"
    )["scenes"][0]
    assert scene["emotional_performances"] == []


def test_explicit_emotion_direction_is_preserved_in_synchronized_performance():
    scene = story.build(
        "রহিম = boy\nকরিম = man\n@ village\n"
        "রহিম (happy): আমার খুব মন খারাপ।\n"
    )["scenes"][0]
    assert scene["emotional_performances"][0]["emotion"] == "happy"
