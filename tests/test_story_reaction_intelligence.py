import story


def _build(first_line):
    return story.build(
        "রহিম = boy\nকরিম = man\n@ village\n"
        + first_line + "\nকরিম: আমি তোমার পাশে আছি।\n"
    )["scenes"][0]


def test_inferred_emotion_plans_listener_reaction_and_scene_metadata():
    scene = _build("রহিম: আমার খুব মন খারাপ।")
    assert len(scene["character_reactions"]) == 1
    event = scene["character_reactions"][0]
    assert event["listener"] == "করিম"
    assert event["emotion"] == "sad"
    actor = next(obj for obj in scene["objects"] if obj.get("name") == "করিম")
    assert any(action.get("expression") == "sad" for action in actor["actions"])


def test_explicit_emotion_direction_overrides_text_inference():
    scene = _build("রহিম (happy): আমার খুব মন খারাপ।")
    assert scene["character_reactions"][0]["emotion"] == "happy"
    actor = next(obj for obj in scene["objects"] if obj.get("name") == "করিম")
    assert any(action.get("expression") == "happy" for action in actor["actions"])


def test_ordinary_neutral_exchange_does_not_add_reaction():
    scene = _build("রহিম: আজ বাজারে যাব।")
    assert scene["character_reactions"] == []


def test_explicit_neutral_direction_suppresses_lexical_emotion_inference():
    scene = _build("রহিম (neutral): আমার খুব মন খারাপ।")
    assert scene["character_reactions"] == []
