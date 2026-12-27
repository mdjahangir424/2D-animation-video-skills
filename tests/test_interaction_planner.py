import math

import pytest

from interaction_planner import infer_interaction, plan_interaction


@pytest.mark.parametrize("text,kind", [
    ("রহিম করিমের সঙ্গে হাত মেলাল", "handshake"),
    ("মা সালাম দিলেন", "greeting"),
    ("সে বন্ধুর হাতে বই দিয়ে দিল", "handover"),
    ("তারা হাই ফাইভ করল", "high_five"),
    ("বন্ধুকে সান্ত্বনা দিল", "reassurance"),
    ("They shook hands after the meeting", "handshake"),
    ("She handed the book to him", "handover"),
])
def test_explicit_interaction_phrase_inference(text, kind):
    assert infer_interaction(text) == kind


def test_ambiguous_text_does_not_infer_interaction():
    assert infer_interaction("রহিম মাঠে গেল") is None


def test_plan_has_symmetric_participants_and_opposing_gaze():
    event = plan_interaction("handshake", "রহিম", "করিম", 1.25, 0.9, 200, 800)
    assert event["participants"] == ["রহিম", "করিম"]
    assert event["start"] == 1.25
    assert event["end"] == 2.15
    assert event["actions"]["রহিম"]["look"] == 32
    assert event["actions"]["করিম"]["look"] == -32
    assert event["actions"]["রহিম"]["arm_pose"] == "explain"
    assert event["contact"] is True


def test_handover_uses_supported_renderer_poses():
    event = plan_interaction("handover", "মা", "ছেলে", 0.5, initiator_x=700, partner_x=300)
    assert event["actions"]["মা"]["arm_pose"] == "explain"
    assert event["actions"]["ছেলে"]["arm_pose"] == "point"


@pytest.mark.parametrize("args", [
    ("unknown", "a", "b", 0),
    ("greeting", "", "b", 0),
    ("greeting", "a", "a", 0),
    ("greeting", "a", "b", -0.1),
    ("greeting", "a", "b", 0, 0),
    ("greeting", "a", "b", 0, 11),
    ("greeting", "a", "b", math.nan),
    ("greeting", "a", "b", 0, 1, 3, 3),
])
def test_invalid_interaction_is_rejected(args):
    with pytest.raises(ValueError):
        plan_interaction(*args)
