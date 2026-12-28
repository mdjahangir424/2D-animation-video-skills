"""Decoded mouth geometry checks against authored viseme profiles."""
from __future__ import annotations
import math
from PIL import Image
from lip_sync import VISEME_GEOMETRY

def mouth_shape_features(image: Image.Image) -> dict | None:
    rgb = image.convert("RGB")
    points = []
    for y in range(rgb.height):
        for x in range(rgb.width):
            red, green, blue = rgb.getpixel((x, y))
            if red >= 65 and red > green * 1.28 and red > blue * 1.12 and green < 190:
                points.append((x, y))
    if len(points) < 2 or rgb.width <= 0 or rgb.height <= 0:
        return None
    xs, ys = [p[0] for p in points], [p[1] for p in points]
    return {"width_ratio": (max(xs)-min(xs)+1)/rgb.width,
            "height_ratio": (max(ys)-min(ys)+1)/rgb.height}

def _expected_profile(viseme):
    profile = VISEME_GEOMETRY.get(str(viseme).upper(), VISEME_GEOMETRY["REST"])
    return profile["width"]/0.84, max(profile["height"], 0.012)/0.54

def viseme_shape_diagnostics(samples, *, min_samples=3, log_tolerance=0.85,
                              has_phoneme_timeline=True):
    if min_samples < 1 or not math.isfinite(float(log_tolerance)) or log_tolerance <= 0:
        raise ValueError("Shape QA thresholds must be finite and positive.")
    valid = []
    for viseme, features in samples:
        if features is None:
            continue
        width, height = float(features["width_ratio"]), float(features["height_ratio"])
        if not math.isfinite(width) or not math.isfinite(height) or width <= 0 or height <= 0:
            raise ValueError("Mouth shape features must be finite and positive.")
        ew, eh = _expected_profile(viseme)
        valid.append((abs(math.log(width/ew)) + abs(math.log(height/eh))) / 2)
    result = {"method": "decoded_mouth_palette_bbox_width_height_vs_renderer_viseme_geometry",
              "sample_count": len(valid), "matched_sample_count": 0,
              "match_rate": None, "mean_log_shape_error": None,
              "log_shape_tolerance": float(log_tolerance)}
    if not has_phoneme_timeline:
        result["status"] = "NO_PHONEME_TIMELINE"
        return result
    if len(valid) < min_samples:
        result["status"] = "INSUFFICIENT_SHAPE_SAMPLES"
        return result
    matched = sum(error <= log_tolerance for error in valid)
    result.update({"matched_sample_count": matched,
                   "match_rate": round(matched/len(valid), 4),
                   "mean_log_shape_error": round(sum(valid)/len(valid), 4),
                   "status": "VISEME_SHAPE_PATTERN_OBSERVED" if matched/len(valid) >= 0.5
                             else "VISEME_SHAPE_MISMATCH_REVIEW"})
    return result



def viseme_class_diagnostics(samples, *, min_samples=3, log_tolerance=0.85,
                             has_phoneme_timeline=True):
    """Break down decoded mouth-shape agreement by authored viseme class."""
    if min_samples < 1 or not math.isfinite(float(log_tolerance)) or log_tolerance <= 0:
        raise ValueError("Class QA thresholds must be finite and positive.")
    result = {
        "method": "decoded_mouth_shape_match_rate_grouped_by_authored_viseme",
        "class_count": 0, "sample_count": 0, "classes": [],
    }
    if not has_phoneme_timeline:
        result["status"] = "NO_PHONEME_TIMELINE"
        return result
    grouped = {}
    for sample in samples:
        if not isinstance(sample, (list, tuple)) or len(sample) != 2:
            raise ValueError("Each class sample must contain viseme and features.")
        viseme, features = str(sample[0]).upper(), sample[1]
        if features is None:
            continue
        width, height = float(features["width_ratio"]), float(features["height_ratio"])
        if not math.isfinite(width) or not math.isfinite(height) or width <= 0 or height <= 0:
            raise ValueError("Mouth shape features must be finite and positive.")
        expected_width, expected_height = _expected_profile(viseme)
        error = (abs(math.log(width / expected_width))
                 + abs(math.log(height / expected_height))) / 2
        grouped.setdefault(viseme, []).append(error)
    rows = []
    for viseme in sorted(grouped):
        errors = grouped[viseme]
        matched = sum(error <= log_tolerance for error in errors)
        rate = matched / len(errors)
        rows.append({
            "viseme": viseme, "sample_count": len(errors),
            "matched_sample_count": matched,
            "match_rate": round(rate, 4),
            "mean_log_shape_error": round(sum(errors) / len(errors), 4),
            "status": ("INSUFFICIENT_CLASS_SAMPLES" if len(errors) < min_samples
                       else "VISEME_CLASS_PATTERN_OBSERVED" if rate >= 0.5
                       else "VISEME_CLASS_SHAPE_REVIEW"),
        })
    result.update({
        "class_count": len(rows),
        "sample_count": sum(row["sample_count"] for row in rows),
        "classes": rows,
    })
    if not rows or all(row["sample_count"] < min_samples for row in rows):
        result["status"] = "INSUFFICIENT_CLASS_SAMPLES"
    elif any(row["status"] == "VISEME_CLASS_SHAPE_REVIEW" for row in rows):
        result["status"] = "VISEME_CLASS_SHAPE_REVIEW"
    else:
        result["status"] = "VISEME_CLASS_PATTERN_OBSERVED"
    return result

def viseme_transition_diagnostics(samples, *, min_transitions=2,
                                   min_feature_delta=0.025,
                                   max_sample_gap_seconds=0.25,
                                   min_visibility=0.35,
                                   has_phoneme_timeline=True):
    """Compare decoded mouth geometry across adjacent authored viseme changes."""
    if min_transitions < 1:
        raise ValueError("Minimum transition count must be positive.")
    settings = (min_feature_delta, max_sample_gap_seconds, min_visibility)
    if any(not math.isfinite(float(v)) for v in settings):
        raise ValueError("Transition settings must be finite.")
    if min_feature_delta < 0 or max_sample_gap_seconds <= 0 or not 0 <= min_visibility <= 1:
        raise ValueError("Transition thresholds are outside their valid ranges.")
    result = {
        "method": "adjacent_decoded_mouth_bbox_delta_at_authored_viseme_changes",
        "sample_count": len(samples), "candidate_transition_count": 0,
        "evaluated_transition_count": 0, "excluded_low_visibility_count": 0,
        "excluded_timestamp_gap_count": 0, "missing_shape_count": 0,
        "changed_transition_count": 0, "change_rate": None,
        "mean_width_delta": None, "mean_height_delta": None,
    }
    if not has_phoneme_timeline:
        result["status"] = "NO_PHONEME_TIMELINE"
        return result
    rows, previous = [], None
    for sample in samples:
        if not isinstance(sample, (list, tuple)) or len(sample) != 4:
            raise ValueError("Each sample must contain timestamp, viseme, features and visibility.")
        timestamp, viseme, features, visibility = sample
        timestamp, visibility = float(timestamp), float(visibility)
        if not math.isfinite(timestamp) or not math.isfinite(visibility) or not 0 <= visibility <= 1:
            raise ValueError("Timestamps and visibility must be finite; visibility must be between 0 and 1.")
        if previous is not None and timestamp <= previous:
            raise ValueError("Transition timestamps must be strictly increasing.")
        previous = timestamp
        rows.append((timestamp, str(viseme).upper(), features, visibility))
    deltas = []
    for a, b in zip(rows, rows[1:]):
        t0, v0, f0, vis0 = a
        t1, v1, f1, vis1 = b
        if v0 == v1:
            continue
        result["candidate_transition_count"] += 1
        if t1 - t0 > max_sample_gap_seconds:
            result["excluded_timestamp_gap_count"] += 1
            continue
        if min(vis0, vis1) < min_visibility:
            result["excluded_low_visibility_count"] += 1
            continue
        if f0 is None or f1 is None:
            result["missing_shape_count"] += 1
            continue
        vals = [float(f["width_ratio"]) for f in (f0, f1)] + [float(f["height_ratio"]) for f in (f0, f1)]
        if any(not math.isfinite(v) or v <= 0 for v in vals):
            raise ValueError("Transition mouth-shape features must be finite and positive.")
        deltas.append((abs(vals[1]-vals[0]), abs(vals[3]-vals[2])))
    result["evaluated_transition_count"] = len(deltas)
    if len(deltas) < min_transitions:
        result["status"] = "INSUFFICIENT_VISIBLE_TRANSITIONS" if result["candidate_transition_count"] else "NO_VISEME_TRANSITIONS"
        return result
    changed = [w >= min_feature_delta or h >= min_feature_delta for w, h in deltas]
    result.update({
        "changed_transition_count": sum(changed),
        "change_rate": round(sum(changed)/len(changed), 4),
        "mean_width_delta": round(sum(w for w, _ in deltas)/len(deltas), 6),
        "mean_height_delta": round(sum(h for _, h in deltas)/len(deltas), 6),
        "status": "VISEME_TRANSITION_PATTERN_OBSERVED" if sum(changed)/len(changed) >= 0.5 else "VISEME_TRANSITION_CHANGE_REVIEW",
    })
    return result



def viseme_response_timing_diagnostics(samples, *, min_transitions=2,
                                        max_response_seconds=0.20,
                                        max_sample_gap_seconds=0.25,
                                        min_visibility=0.35,
                                        has_phoneme_timeline=True):
    """Estimate decoded shape response delay after sampled authored viseme changes.

    The first decoded sample carrying the new authored class is the timing anchor.
    A response is observed when a later visible sample is geometrically closer to
    the new class profile than to the preceding class profile. This is a bounded
    renderer-specific heuristic, not an acoustic or perceptual lip-sync measure.
    """
    if min_transitions < 1:
        raise ValueError("Minimum transition count must be positive.")
    settings = (max_response_seconds, max_sample_gap_seconds, min_visibility)
    if any(not math.isfinite(float(value)) for value in settings):
        raise ValueError("Response timing settings must be finite.")
    if max_response_seconds < 0 or max_sample_gap_seconds <= 0 or not 0 <= min_visibility <= 1:
        raise ValueError("Response timing thresholds are outside their valid ranges.")
    result = {
        "method": "decoded_shape_preference_delay_after_sampled_authored_viseme_change",
        "candidate_transition_count": 0, "evaluated_transition_count": 0,
        "excluded_low_visibility_count": 0, "excluded_timestamp_gap_count": 0,
        "missing_shape_count": 0, "delayed_transition_count": 0,
        "mean_response_delay_seconds": None, "max_response_delay_seconds": None,
        "transitions": [],
    }
    if not has_phoneme_timeline:
        result["status"] = "NO_PHONEME_TIMELINE"
        return result
    rows = []
    previous_time = None
    for sample in samples:
        if not isinstance(sample, (list, tuple)) or len(sample) != 4:
            raise ValueError("Each response sample must contain timestamp, viseme, features and visibility.")
        timestamp, viseme, features, visibility = sample
        timestamp, visibility = float(timestamp), float(visibility)
        if not math.isfinite(timestamp) or not math.isfinite(visibility) or not 0 <= visibility <= 1:
            raise ValueError("Timestamps and visibility must be finite; visibility must be between 0 and 1.")
        if previous_time is not None and timestamp <= previous_time:
            raise ValueError("Response timestamps must be strictly increasing.")
        previous_time = timestamp
        if features is not None:
            if not isinstance(features, dict) or not {"width_ratio", "height_ratio"} <= set(features):
                raise ValueError("Response mouth-shape features must include width_ratio and height_ratio.")
            feature_values = (float(features["width_ratio"]), float(features["height_ratio"]))
            if any(not math.isfinite(value) or value <= 0 for value in feature_values):
                raise ValueError("Response mouth-shape features must be finite and positive.")
        rows.append((timestamp, str(viseme).upper(), features, visibility))
    delays = []
    for index in range(1, len(rows)):
        old_time, old_viseme, _, _ = rows[index - 1]
        new_time, new_viseme, new_features, new_visibility = rows[index]
        if old_viseme == new_viseme:
            continue
        result["candidate_transition_count"] += 1
        if new_time - old_time > max_sample_gap_seconds:
            result["excluded_timestamp_gap_count"] += 1
            continue
        if new_visibility < min_visibility:
            result["excluded_low_visibility_count"] += 1
            continue
        if new_features is None:
            result["missing_shape_count"] += 1
            continue
        observed_delay = None
        for timestamp, viseme, features, visibility in rows[index:]:
            if timestamp - new_time > max_response_seconds:
                break
            if viseme != new_viseme:
                break
            if visibility < min_visibility or features is None:
                continue
            values = (float(features["width_ratio"]), float(features["height_ratio"]))
            if any(not math.isfinite(value) or value <= 0 for value in values):
                raise ValueError("Response mouth-shape features must be finite and positive.")
            new_error = _shape_error(new_viseme, features)
            old_error = _shape_error(old_viseme, features)
            if new_error <= old_error:
                observed_delay = timestamp - new_time
                break
        if observed_delay is None:
            result["delayed_transition_count"] += 1
            result["transitions"].append({
                "from_viseme": old_viseme, "to_viseme": new_viseme,
                "anchor_time_seconds": round(new_time, 4),
                "response_delay_seconds": None, "status": "RESPONSE_NOT_OBSERVED_WITHIN_WINDOW",
            })
        else:
            delays.append(observed_delay)
            result["transitions"].append({
                "from_viseme": old_viseme, "to_viseme": new_viseme,
                "anchor_time_seconds": round(new_time, 4),
                "response_delay_seconds": round(observed_delay, 4),
                "status": "SHAPE_RESPONSE_OBSERVED",
            })
    result["evaluated_transition_count"] = len(delays) + result["delayed_transition_count"]
    if result["evaluated_transition_count"] < min_transitions:
        result["status"] = ("NO_VISEME_TRANSITIONS" if not result["candidate_transition_count"]
                            else "INSUFFICIENT_VISIBLE_TRANSITIONS")
        return result
    result.update({
        "mean_response_delay_seconds": round(sum(delays) / len(delays), 4) if delays else None,
        "max_response_delay_seconds": round(max(delays), 4) if delays else None,
        "status": ("VISEME_RESPONSE_TIMING_OBSERVED"
                   if result["delayed_transition_count"] == 0
                   else "VISEME_RESPONSE_TIMING_REVIEW"),
    })
    return result


def _shape_error(viseme, features):
    width, height = float(features["width_ratio"]), float(features["height_ratio"])
    if not math.isfinite(width) or not math.isfinite(height) or width <= 0 or height <= 0:
        raise ValueError("Response mouth-shape features must be finite and positive.")
    expected_width, expected_height = _expected_profile(viseme)
    return (abs(math.log(width / expected_width))
            + abs(math.log(height / expected_height))) / 2


def viseme_hold_stability_diagnostics(samples, *, min_runs=2,
                                      min_run_samples=3,
                                      max_sample_gap_seconds=0.25,
                                      min_visibility=0.35,
                                      log_tolerance=0.85,
                                      max_mean_log_error=0.85,
                                      max_error_drift=0.45,
                                      has_phoneme_timeline=True):
    """Measure decoded mouth-shape agreement and drift within authored viseme holds.

    Contiguous samples with the same authored viseme form a hold run. Long
    timestamp gaps split runs; low-visibility and missing-shape samples are
    excluded. This is a renderer-specific, read-only geometry heuristic.
    """
    if min_runs < 1 or min_run_samples < 2:
        raise ValueError("Minimum hold-run and sample counts must be positive.")
    settings = (max_sample_gap_seconds, min_visibility, log_tolerance,
                max_mean_log_error, max_error_drift)
    if any(not math.isfinite(float(value)) for value in settings):
        raise ValueError("Hold stability settings must be finite.")
    if (max_sample_gap_seconds <= 0 or not 0 <= min_visibility <= 1
            or log_tolerance <= 0 or max_mean_log_error <= 0
            or max_error_drift < 0):
        raise ValueError("Hold stability thresholds are outside their valid ranges.")
    result = {
        "method": "decoded_mouth_shape_error_and_drift_within_authored_viseme_holds",
        "candidate_run_count": 0, "evaluated_run_count": 0,
        "excluded_short_run_count": 0, "excluded_low_visibility_count": 0,
        "missing_shape_count": 0, "runs": [],
        "mean_log_shape_error": None, "max_error_drift": None,
    }
    if not has_phoneme_timeline:
        result["status"] = "NO_PHONEME_TIMELINE"
        return result

    rows = []
    previous_time = None
    for sample in samples:
        if not isinstance(sample, (list, tuple)) or len(sample) != 4:
            raise ValueError("Each hold sample must contain timestamp, viseme, features and visibility.")
        timestamp, viseme, features, visibility = sample
        timestamp, visibility = float(timestamp), float(visibility)
        if (not math.isfinite(timestamp) or not math.isfinite(visibility)
                or not 0 <= visibility <= 1):
            raise ValueError("Hold timestamps and visibility must be finite; visibility must be between 0 and 1.")
        if previous_time is not None and timestamp <= previous_time:
            raise ValueError("Hold timestamps must be strictly increasing.")
        previous_time = timestamp
        if features is not None:
            if not isinstance(features, dict) or not {"width_ratio", "height_ratio"} <= set(features):
                raise ValueError("Hold mouth-shape features must include width_ratio and height_ratio.")
            values = (float(features["width_ratio"]), float(features["height_ratio"]))
            if any(not math.isfinite(value) or value <= 0 for value in values):
                raise ValueError("Hold mouth-shape features must be finite and positive.")
        rows.append((timestamp, str(viseme).upper(), features, visibility))

    grouped_runs = []
    current = []
    for row in rows:
        if current and (row[1] != current[-1][1]
                        or row[0] - current[-1][0] > max_sample_gap_seconds):
            grouped_runs.append(current)
            current = []
        current.append(row)
    if current:
        grouped_runs.append(current)

    evaluated_errors = []
    evaluated_drifts = []
    for run in grouped_runs:
        if len(run) < min_run_samples:
            result["excluded_short_run_count"] += 1
            continue
        result["candidate_run_count"] += 1
        viseme = run[0][1]
        errors = []
        for _, _, features, visibility in run:
            if visibility < min_visibility:
                result["excluded_low_visibility_count"] += 1
                continue
            if features is None:
                result["missing_shape_count"] += 1
                continue
            errors.append(_shape_error(viseme, features))
        if len(errors) < min_run_samples:
            result["excluded_short_run_count"] += 1
            continue
        mean_error = sum(errors) / len(errors)
        max_error = max(errors)
        drift = abs(errors[-1] - errors[0])
        match_rate = sum(error <= log_tolerance for error in errors) / len(errors)
        stable = mean_error <= max_mean_log_error and drift <= max_error_drift
        result["runs"].append({
            "viseme": viseme, "start_time_seconds": round(run[0][0], 4),
            "end_time_seconds": round(run[-1][0], 4),
            "sample_count": len(errors),
            "mean_log_shape_error": round(mean_error, 4),
            "max_log_shape_error": round(max_error, 4),
            "error_drift": round(drift, 4),
            "match_rate": round(match_rate, 4),
            "status": "VISEME_HOLD_STABLE" if stable else "VISEME_HOLD_DRIFT_REVIEW",
        })
        evaluated_errors.append(mean_error)
        evaluated_drifts.append(drift)

    result["evaluated_run_count"] = len(evaluated_errors)
    if len(evaluated_errors) < min_runs:
        result["status"] = ("NO_VISEME_HOLD_RUNS" if not result["candidate_run_count"]
                            else "INSUFFICIENT_VISIBLE_HOLD_RUNS")
        return result
    result.update({
        "mean_log_shape_error": round(sum(evaluated_errors) / len(evaluated_errors), 4),
        "max_error_drift": round(max(evaluated_drifts), 4),
        "status": ("VISEME_HOLD_STABILITY_OBSERVED"
                   if all(run["status"] == "VISEME_HOLD_STABLE" for run in result["runs"])
                   else "VISEME_HOLD_STABILITY_REVIEW"),
    })
    return result
