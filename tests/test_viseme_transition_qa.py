import pytest

from viseme_shape_qa import viseme_transition_smoothness_diagnostics


def _shape(width, height):
    return {"width_ratio": width, "height_ratio": height}


def test_transition_smoothness_accepts_gradual_shape_changes():
    samples = [
        (0.00, "AA", _shape(0.20, 0.10)),
        (0.05, "O", _shape(0.21, 0.105)),
        (0.10, "MBP", _shape(0.22, 0.11)),
        (0.15, "AA", _shape(0.23, 0.115)),
    ]
    result = viseme_transition_smoothness_diagnostics(samples)
    assert result["status"] == "TRANSITION_SMOOTHNESS_PATTERN_OBSERVED"
    assert result["transition_count"] == 3
    assert result["abrupt_transition_count"] == 0


def test_transition_smoothness_flags_repeated_abrupt_shape_jumps():
    samples = [
        (0.00, "AA", _shape(0.30, 0.20)),
        (0.05, "O", _shape(0.03, 0.02)),
        (0.10, "MBP", _shape(0.31, 0.21)),
        (0.15, "AA", _shape(0.025, 0.018)),
    ]
    result = viseme_transition_smoothness_diagnostics(samples)
    assert result["status"] == "ABRUPT_VISEME_TRANSITION_REVIEW"
    assert result["abrupt_transition_count"] == 3
    assert result["abrupt_transition_rate"] == 1.0


def test_transition_smoothness_ignores_same_viseme_and_large_sampling_gaps():
    samples = [
        (0.00, "AA", _shape(0.20, 0.10)),
        (0.05, "AA", _shape(0.22, 0.11)),
        (0.50, "O", _shape(0.21, 0.10)),
    ]
    result = viseme_transition_smoothness_diagnostics(samples)
    assert result["transition_count"] == 0
    assert result["status"] == "INSUFFICIENT_TRANSITION_SAMPLES"


def test_transition_smoothness_reports_missing_timeline():
    result = viseme_transition_smoothness_diagnostics(
        [], has_phoneme_timeline=False
    )
    assert result["status"] == "NO_PHONEME_TIMELINE"


def test_transition_smoothness_rejects_invalid_features_and_timestamps():
    with pytest.raises(ValueError, match="finite and positive"):
        viseme_transition_smoothness_diagnostics(
            [(0.0, "AA", _shape(float("nan"), 0.1))]
        )
    with pytest.raises(ValueError, match="strictly increasing"):
        viseme_transition_smoothness_diagnostics([
            (0.0, "AA", _shape(0.2, 0.1)),
            (0.0, "O", _shape(0.1, 0.1)),
        ])
