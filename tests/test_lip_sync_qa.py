from lip_sync_qa import diagnose_scene


def sample():
    return {
        "objects": [
            {"type": "person", "speaker_id": "রাহিম", "lip_sync": True, "speaking": [[0.5, 1.5]]},
            {"type": "person", "speaker_id": "করিম", "lip_sync": True, "speaking": [[1.75, 2.5]]},
        ],
        "captions": [
            {"start": 0.5, "end": 1.5, "speaker_id": "রাহিম", "speaker": "রাহিম", "text": "চলো"},
            {"start": 1.75, "end": 2.5, "speaker_id": "করিম", "speaker": "করিম", "text": "যাই"},
            {"start": 2.55, "end": 2.9, "speaker_id": None, "speaker": "narrator", "text": "গ্রামের সকাল"},
        ],
    }


def test_two_speakers_and_narration_are_attributed():
    report = diagnose_scene(sample())
    assert report["result"] == "PASS_WITH_LIMITATION"
    assert report["dialogue_speaker_count"] == 2
    assert report["narration_caption_count"] == 1
    assert all(x["lip_sync_mode"] == "audio_energy" for x in report["characters"])


def test_unknown_caption_speaker_fails():
    data = sample()
    data["captions"][0]["speaker_id"] = "অজানা"
    report = diagnose_scene(data)
    assert report["result"] == "FAIL"
    assert any("no matching character" in x for x in report["errors"])


def test_caption_outside_speaker_interval_fails():
    data = sample()
    data["captions"][0]["end"] = 1.8
    report = diagnose_scene(data)
    assert report["result"] == "FAIL"
    assert any("not covered" in x for x in report["errors"])


def test_phoneme_viseme_timeline_is_sampled():
    data = sample()
    data["objects"][0]["phonemes"] = [
        {"start": 0.5, "end": 0.8, "phoneme": "m", "speaker_id": "রাহিম"},
        {"start": 0.8, "end": 1.1, "phoneme": "a", "speaker_id": "রাহিম"},
    ]
    report = diagnose_scene(data)
    rahim = next(x for x in report["characters"] if x["speaker_id"] == "রাহিম")
    assert rahim["lip_sync_mode"] == "phoneme_viseme"
    assert [x["viseme"] for x in rahim["sampled_visemes"]] == ["MBP", "AA"]
    assert [x["mouth_shape"] for x in rahim["sampled_visemes"]] == ["closed", "open"]


def test_phoneme_assigned_to_wrong_speaker_fails():
    data = sample()
    data["objects"][0]["phonemes"] = [
        {"start": 0.5, "end": 0.8, "phoneme": "m", "speaker_id": "করিম"},
    ]
    report = diagnose_scene(data)
    assert report["result"] == "FAIL"
    assert any("outside its speaker timeline" in x for x in report["errors"])


def test_enriched_phoneme_metadata_is_reported():
    data = sample()
    data["objects"][0]["phonemes"] = [
        {"phone_id": "p1", "word_id": "w1", "start": 0.5, "end": 0.8,
         "phoneme": "m", "speaker_id": "রাহিম", "timing_source": "estimated"},
        {"phone_id": "p2", "word_id": "w1", "start": 0.8, "end": 1.1,
         "phoneme": "a", "speaker_id": "রাহিম", "timing_source": "reviewed"},
    ]
    report = diagnose_scene(data)
    actor = next(x for x in report["characters"] if x["speaker_id"] == "রাহিম")
    assert actor["timing_provenance_counts"] == {"estimated": 1, "reviewed": 1}


def test_duplicate_phone_ids_and_missing_word_ids_fail():
    data = sample()
    data["objects"][0]["phonemes"] = [
        {"phone_id": "same", "word_id": "w1", "start": 0.5, "end": 0.8,
         "phoneme": "m", "speaker_id": "রাহিম", "timing_source": "estimated"},
        {"phone_id": "same", "word_id": "", "start": 0.8, "end": 1.1,
         "phoneme": "a", "speaker_id": "রাহিম", "timing_source": "estimated"},
    ]
    report = diagnose_scene(data)
    assert report["result"] == "FAIL"
    assert any("duplicate or empty phone_id" in error for error in report["errors"])
    assert any("no word_id" in error for error in report["errors"])


def test_unknown_timing_provenance_fails():
    data = sample()
    data["objects"][0]["phonemes"] = [
        {"phone_id": "p1", "word_id": "w1", "start": 0.5, "end": 0.8,
         "phoneme": "m", "speaker_id": "রাহিম", "timing_source": "guessed"},
    ]
    report = diagnose_scene(data)
    assert report["result"] == "FAIL"
    assert any("invalid timing_source" in error for error in report["errors"])


def test_out_of_order_phoneme_intervals_fail():
    data = sample()
    data["objects"][0]["phonemes"] = [
        {"start": 0.9, "end": 1.1, "phoneme": "a", "speaker_id": "রাহিম"},
        {"start": 0.6, "end": 0.8, "phoneme": "m", "speaker_id": "রাহিম"},
    ]
    report = diagnose_scene(data)
    assert report["result"] == "FAIL"
    assert any("out of chronological order" in error for error in report["errors"])


def test_overlapping_phoneme_intervals_fail():
    data = sample()
    data["objects"][0]["phonemes"] = [
        {"start": 0.5, "end": 0.9, "phoneme": "m", "speaker_id": "রাহিম"},
        {"start": 0.8, "end": 1.1, "phoneme": "a", "speaker_id": "রাহিম"},
    ]
    report = diagnose_scene(data)
    assert report["result"] == "FAIL"
    assert any("overlapping phoneme intervals" in error for error in report["errors"])


def test_ng54_transcript_inventory_and_media_duration_are_reported():
    data = sample()
    data["transcript_words"] = [
        {"word_id": "w1", "word": "চলো", "start": 0.5, "end": 1.0},
    ]
    data["media_duration_seconds"] = 3.0
    data["objects"][0]["phonemes"] = [
        {"phone_id": "p1", "word_id": "w1", "word": "চলো",
         "start": 0.5, "end": 0.8, "phoneme": "tʃ", "speaker_id": "রাহিম"},
    ]
    report = diagnose_scene(data)
    assert report["result"] == "PASS_WITH_LIMITATION"
    assert report["transcript_validation"]["result"] == "PASS"
    assert report["transcript_validation"]["transcript_word_count"] == 1


def test_ng54_media_duration_overrun_fails_scene_qa():
    data = sample()
    data["media_duration_seconds"] = 1.0
    data["objects"][0]["phonemes"] = [
        {"phone_id": "p1", "word_id": "w1", "start": 0.5, "end": 1.2,
         "phoneme": "a", "speaker_id": "রাহিম"},
    ]
    report = diagnose_scene(data)
    assert report["result"] == "FAIL"
    assert any("exceeds media duration" in error for error in report["errors"])
