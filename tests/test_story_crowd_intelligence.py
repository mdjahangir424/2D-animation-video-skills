import story


def _scene(lines):
    source = "রহিম = boy\nকরিম = man\nসালমা = woman\n@ village\n" + lines
    return story.build(source)["scenes"][0]


def test_background_reaction_adds_deterministic_individual_micro_actions():
    scene = _scene(
        "রহিম (background_react): সবাই হাততালি দিল!\n"
        "করিম: দারুণ!\n"
    )
    event = scene["crowd_behaviors"][0]
    assert event["type"] == "individual_crowd_behavior"
    assert set(event["behaviors"]) == {"সালমা", "করিম"} - {"করিম"}
    actor = next(obj for obj in scene["objects"] if obj.get("name") == "সালমা")
    assert any("head_nod" in action or "blink" in action or "look" in action
               for action in actor["actions"])


def test_crowd_micro_actions_do_not_change_speakers_or_ordinary_scenes():
    scene = _scene("রহিম: কেমন আছো?\nকরিম: ভালো আছি।\n")
    assert scene["crowd_behaviors"] == []
    actors = {obj["name"]: obj for obj in scene["objects"] if obj.get("type") == "person"}
    assert actors["রহিম"]["speaker_id"] == "রহিম"
    assert actors["করিম"]["speaker_id"] == "করিম"
