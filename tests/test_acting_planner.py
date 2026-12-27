import pytest

from acting_planner import infer_emotion, infer_pose, infer_scene_mood, plan_beat


@pytest.mark.parametrize("text, expected", [
    ("মা, আমার খুব মন খারাপ।", "sad"),
    ("সে রেগে গিয়ে চিৎকার করল।", "angry"),
    ("হঠাৎ দরজায় কে এলো!", "surprised"),
    ("আজ আমরা খুব খুশি।", "happy"),
    ("আজ নদীর ধারে বসে আছি।", None),
])
def test_bengali_emotion_inference(text, expected):
    assert infer_emotion(text) == expected


@pytest.mark.parametrize("text, expected", [
    ("ওইদিকে দেখো!", "point"),
    ("বিদায় বন্ধু।", "wave"),
    ("কেন এমন হলো?", "think"),
    ("জানি না কী করব।", "shrug"),
    ("চলো, আমরা জিতেছি!", "cheer"),
])
def test_bengali_gesture_inference(text, expected):
    assert infer_pose(text) == expected


def test_explicit_directions_override_inference():
    cues = plan_beat("আমি খুব দুঃখিত।", ("happy", "wave"))
    assert cues["expression"] == "happy"
    assert cues["arm_pose"] == "wave"
    assert cues["source"] == "explicit"


def test_inferred_acting_has_a_safe_default():
    cues = plan_beat("আজ মাঠে গরু চরাতে যাব।")
    assert cues == {"expression": "smile", "arm_pose": "explain", "source": "inferred"}


def test_affirmation_adds_a_small_head_nod():
    assert plan_beat("হ্যাঁ, ঠিক আছে।")["head_nod"] == 0.045


def test_explicit_scene_mood_wins():
    assert infer_scene_mood(["কষ্ট পেলাম"], "happy") == "happy"


def test_scene_mood_is_inferred_from_story_text():
    assert infer_scene_mood(["আজ আমরা খুব খুশি।"]) == "happy"
    assert infer_scene_mood(["আমার মন খারাপ।"]) == "sad"
