import story


def test_dialogue_gaze_tracks_the_other_character():
    script = (
        "মা = woman\nরাহিম = boy\n@ village\n"
        "মা: কোথায় যাচ্ছিস?\n"
        "রাহিম: মাঠে যাচ্ছি।\n"
    )
    scene = story.build(script)["scenes"][0]
    actors = {obj["name"]: obj for obj in scene["objects"] if obj.get("type") == "person"}
    mother_line = actors["মা"]["actions"][0]
    son_line = next(action for action in actors["রাহিম"]["actions"] if "arm_pose" in action)
    assert mother_line["look"] == 32
    assert son_line["look"] == -32


def test_explicit_camera_direction_stays_authoritative_with_gaze_planning():
    script = (
        "মা = woman\nরাহিম = boy\n@ village\n"
        "মা (closeup): কোথায় যাচ্ছিস?\n"
        "রাহিম: মাঠে যাচ্ছি।\n"
    )
    scene = story.build(script)["scenes"][0]
    assert scene["shots"][0]["shot"] == "closeup"
    assert scene["shots"][0]["target"] == "মা"
    assert any("look" in action for obj in scene["objects"] for action in obj.get("actions", []))
