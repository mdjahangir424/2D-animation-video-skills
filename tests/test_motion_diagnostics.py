import pytest

from motion_diagnostics import (
    approximate_pose_overlaps,
    character_continuity_warnings,
    validate_motion_timeline,
)


def test_motion_timeline_accepts_sorted_and_unsorted_valid_actions():
    assert validate_motion_timeline([{"at": 2, "walk": True}, {"at": 1, "walk": False}], 3)


@pytest.mark.parametrize("actions", [
    [{"at": -1, "walk": True}],
    [{"at": float("nan"), "walk": True}],
    [{"at": 1, "walk": True}, {"at": 1, "walk": False}],
    [{"at": 5, "walk": True}],
    [{"at": 1, "blend": -0.1}],
])
def test_motion_timeline_rejects_invalid_or_conflicting_actions(actions):
    with pytest.raises((TypeError, ValueError)):
        validate_motion_timeline(actions, 4)


def test_character_continuity_reports_wardrobe_changes_for_recurring_ids():
    scenes = [
        {"objects": [{"type": "person", "character_id": "rahim", "preset": "boy", "shirt": "#123456"}]},
        {"objects": [{"type": "person", "character_id": "rahim", "preset": "boy", "shirt": "#654321"}]},
    ]
    warnings = character_continuity_warnings(scenes)
    assert len(warnings) == 1
    assert warnings[0]["field"] == "shirt"
    assert warnings[0]["scene"] == 2


def test_pose_overlap_check_is_a_review_hint_not_a_hard_failure():
    objects = [
        {"type": "person", "character_id": "a", "x": 100, "size": 200},
        {"type": "person", "character_id": "b", "x": 180, "size": 200},
        {"type": "animal", "x": 140, "size": 100},
    ]
    result = approximate_pose_overlaps(objects)
    assert len(result) == 1
    assert result[0]["left"] == "a"
    assert result[0]["right"] == "b"
