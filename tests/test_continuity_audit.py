import pytest

from continuity_audit import audit_story_continuity
import story


def person(name="রাহিম", preset="boy", x=400, y=600, size=300, facing=1):
    return {"type": "person", "name": name, "character_id": name,
            "preset": preset, "x": x, "y": y, "size": size, "facing": facing}


def test_recurring_character_is_reported_stable_across_scenes():
    report = audit_story_continuity([
        {"objects": [person()], "environment": "village", "time": "morning"},
        {"objects": [person()], "environment": "river", "time": "sunset"},
    ])
    assert report["status"] == "clear"
    assert report["character_checks"] == [
        {"character_id": "রাহিম", "scenes": [1, 2], "status": "stable"}
    ]
    assert report["warnings"] == []
    assert report["environment_transitions"][0]["classification"] == "explicit_scene_transition"
    assert report["environment_transitions"][0]["changes"]["environment"] == {
        "from": "village", "to": "river"
    }


def test_character_preset_position_and_scale_drift_are_reported_without_mutation():
    first, second = person(), person(preset="man", x=450, size=280)
    scenes = [{"objects": [first]}, {"objects": [second]}]
    report = audit_story_continuity(scenes)
    assert report["status"] == "warnings"
    assert report["character_checks"][0]["status"] == "drift"
    changed = {item["field"] for item in report["warnings"][0]["changes"]}
    assert changed == {"preset", "x", "size"}
    assert second["preset"] == "man" and second["x"] == 450


def test_character_can_skip_scenes_and_is_compared_to_first_appearance():
    report = audit_story_continuity([
        {"objects": [person()]},
        {"objects": []},
        {"objects": [person(facing=-1)]},
    ])
    assert report["warnings"][0]["baseline_scene"] == 1
    assert report["warnings"][0]["scene"] == 3
    assert report["warnings"][0]["changes"][0]["field"] == "facing"


def test_story_compiler_attaches_continuity_report_and_keeps_scene_data():
    script = (
        "রাহিম = boy\nমা = woman\n"
        "@ village | morning\nরাহিম: মা, চলি।\nমা: সাবধানে যাস।\n"
        "@ river | sunset | rain\nমা: নদীর ঘাটে যা।\nরাহিম: যাচ্ছি।\n"
    )
    cfg = story.build(script)
    report = cfg["continuity_audit"]
    assert report["status"] == "clear"
    assert {item["character_id"] for item in report["character_checks"]} == {"রাহিম", "মা"}
    assert report["environment_transitions"][0]["changes"]["weather"] == {
        "from": None, "to": "rain"
    }
    assert len(cfg["scenes"]) == 2


@pytest.mark.parametrize("scenes", [None, {}, [None], [{"objects": None}]])
def test_invalid_audit_input_is_rejected(scenes):
    with pytest.raises(ValueError):
        audit_story_continuity(scenes)
