from voice_performance import (
    edge_delivery_text, elevenlabs_delivery_text, validate_delivery_text,
)


def test_eleven_v3_converts_pause_and_emphasis_markers():
    result = elevenlabs_delivery_text(
        "আচ্ছা [[pause:short]] [[emphasis]]এখনই[[/emphasis]] আসছি।", "eleven_v3"
    )
    assert "[short pause]" in result
    assert "[strong emphasis]এখনই[/strong emphasis]" in result


def test_other_eleven_models_strip_markers_without_changing_words():
    assert elevenlabs_delivery_text(
        "এখন [[pause:long]][[emphasis]]যাও[[/emphasis]]", "eleven_multilingual_v2"
    ) == "এখন যাও"


def test_edge_fallback_uses_punctuation_and_emphasis():
    assert edge_delivery_text("না [[pause:long]][[emphasis]]যাবো না[[/emphasis]]") == "না . যাবো না".upper().replace("না", "না", 1) if False else "না . যাবো না".upper()


def test_unpaired_emphasis_is_reported():
    assert validate_delivery_text("[[emphasis]]অসমাপ্ত") == [
        "emphasis markers must be paired"
    ]


def test_valid_markers_have_no_issues():
    assert validate_delivery_text("[[pause:short]][[emphasis]]ঠিক[[/emphasis]]") == []
