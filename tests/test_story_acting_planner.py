import story


def test_dialogue_compiler_infers_emotion_and_gesture_from_bengali():
    cfg = story.build("রাহিম = boy\nরাহিম: আজ আমি খুব খুশি!\n")
    actor = next(obj for obj in cfg["scenes"][0]["objects"] if obj["type"] == "person")
    assert actor["actions"][0]["expression"] == "happy"
    assert actor["actions"][0]["arm_pose"] == "explain"  # joy shows on the face, not by raising both arms
    assert cfg["scenes"][0]["mood"] == "happy"


def test_explicit_script_emotion_and_pose_override_inference():
    cfg = story.build("রাহিম = boy\nরাহিম (sad, think): আজ আমি খুব খুশি!\n")
    actor = next(obj for obj in cfg["scenes"][0]["objects"] if obj["type"] == "person")
    assert actor["actions"][0]["expression"] == "sad"
    assert actor["actions"][0]["arm_pose"] == "think"


def test_affirmative_dialogue_adds_head_nod_action():
    cfg = story.build("রাহিম = boy\nরাহিম: হ্যাঁ, ঠিক আছে।\n")
    actor = next(obj for obj in cfg["scenes"][0]["objects"] if obj["type"] == "person")
    assert actor["actions"][0]["head_nod"] == 0.045


def test_explicit_scene_music_mood_is_preserved():
    cfg = story.build("~ calm\nরাহিম = boy\nরাহিম: আজ আমি খুব খুশি!\n")
    assert cfg["scenes"][0]["mood"] == "calm"
