from lip_sync import viseme_geometry, viseme_at, phoneme_to_viseme


def test_bengali_viseme_geometry_distinguishes_round_and_wide_vowels():
    round_shape = viseme_geometry("O", 1.0)
    wide_shape = viseme_geometry("EE", 1.0)
    assert round_shape["shape"] == "round"
    assert wide_shape["shape"] == "wide"
    assert round_shape["width"] < wide_shape["width"]
    assert round_shape["height"] > wide_shape["height"]


def test_closed_lips_remain_closed_for_bilabials():
    profile = viseme_geometry("MBP", 1.0)
    assert profile["shape"] == "closed"
    assert profile["height"] == 0.0


def test_fv_and_sibilant_have_distinct_shapes():
    assert viseme_geometry("FV")["shape"] == "lip_bite"
    assert viseme_geometry("SS")["shape"] == "teeth"


def test_viseme_geometry_clamps_opening():
    assert viseme_geometry("AA", 2.0)["height"] == viseme_geometry("AA", 1.0)["height"]
    assert viseme_geometry("AA", -1.0)["height"] == 0.0


def test_bengali_phone_variants_keep_viseme_mapping():
    assert phoneme_to_viseme("pʰ") == "MBP"
    assert phoneme_to_viseme("t͡ʃ") == "CH"
    assert phoneme_to_viseme("ɔ") == "O"
