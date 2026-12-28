from subtitle_sync_qa import audit_config, diagnose_scene


def base_scene():
    return {
        "objects": [
            {"type": "person", "speaker_id": "রাহিম", "lip_sync": True,
             "speaking": [[0.5, 1.5]],
             "phonemes": [
                 {"start": 0.5, "end": 0.9, "phoneme": "m", "speaker_id": "রাহিম"},
                 {"start": 0.9, "end": 1.5, "phoneme": "a", "speaker_id": "রাহিম"},
             ]},
        ],
        "captions": [
            {"start": 0.5, "end": 1.5, "speaker_id": "রাহিম", "text": "আমি যাব"},
        ],
    }


def test_valid_caption_and_phone_timeline_reports_visemes():
    report = diagnose_scene(base_scene())
    assert report["result"] == "PASS"
    character = report["characters"][0]
    assert character["lip_sync_mode"] == "phoneme_viseme_metadata"
    assert [item["viseme"] for item in character["viseme_samples"]] == ["MBP", "AA"]
    assert character["caption_phoneme_coverage"][0]["phoneme_coverage_fraction"] == 1.0


def test_caption_without_matching_speaker_fails():
    scene = base_scene()
    scene["captions"][0]["speaker_id"] = "করিম"
    report = diagnose_scene(scene)
    assert report["result"] == "FAIL"
    assert any("no matching character" in str(item) for item in report["errors"])


def test_caption_boundary_drift_is_reported():
    scene = base_scene()
    scene["captions"][0]["start"] = 0.25
    report = diagnose_scene(scene, boundary_tolerance=0.08)
    assert report["result"] == "PASS_WITH_LIMITATION"
    assert any(item.get("type") == "caption_speaker_boundary_drift" for item in report["warnings"])


def test_same_speaker_caption_overlap_fails():
    scene = base_scene()
    scene["captions"].append(
        {"start": 1.2, "end": 1.7, "speaker_id": "রাহিম", "text": "আবার বলি"}
    )
    scene["objects"][0]["speaking"].append([1.2, 1.7])
    report = diagnose_scene(scene)
    assert report["result"] == "FAIL"
    assert any(item.get("type") == "caption_overlap" for item in report["errors"])


def test_cross_speaker_caption_overlap_is_warning():
    scene = base_scene()
    scene["objects"].append(
        {"type": "person", "speaker_id": "করিম", "speaking": [[1.2, 1.8]]}
    )
    scene["captions"].append(
        {"start": 1.2, "end": 1.8, "speaker_id": "করিম", "text": "হ্যাঁ"}
    )
    report = diagnose_scene(scene)
    assert report["result"] == "PASS_WITH_LIMITATION"
    assert any(item.get("type") == "caption_overlap" for item in report["warnings"])


def test_audio_energy_mode_is_explicitly_limited():
    scene = base_scene()
    scene["objects"][0].pop("phonemes")
    report = diagnose_scene(scene)
    assert report["result"] == "PASS_WITH_LIMITATION"
    assert report["characters"][0]["lip_sync_mode"] == "audio_energy"
    assert any(item.get("type") == "audio_energy_only" for item in report["warnings"])


def test_invalid_intervals_and_phone_overlap_fail():
    scene = base_scene()
    scene["objects"][0]["phonemes"].append(
        {"start": 0.8, "end": 1.0, "phoneme": "a"}
    )
    scene["captions"].append(
        {"start": 2.0, "end": 2.0, "speaker_id": "রাহিম", "text": "ভুল"}
    )
    report = diagnose_scene(scene)
    assert report["result"] == "FAIL"
    assert any("overlapping phoneme" in str(item) for item in report["errors"])
    assert any("invalid start/end" in str(item) for item in report["errors"])


def test_config_audit_aggregates_scene_results():
    report = audit_config({"fps": 24, "scenes": [base_scene()]})
    assert report["scene_count"] == 1
    assert report["result"] == "PASS"
