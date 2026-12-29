"""Evaluate forced-alignment output against manually reviewed Bengali reference timings.

This module does not align audio. It scores normalized word/phone intervals from
any aligner against a small, manually annotated gold set so model choices can be
compared without treating estimated timestamps as ground truth.
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import _paths  # noqa: E402,F401  (adds the project folders)

import argparse
import json
import math
import statistics
from pathlib import Path
from typing import Iterable


def _valid_interval(item: dict) -> tuple[float, float] | None:
    try:
        start, end = float(item["start"]), float(item["end"])
    except (KeyError, TypeError, ValueError):
        return None
    if not math.isfinite(start) or not math.isfinite(end) or start < 0 or end <= start:
        return None
    return start, end


def _key(item: dict, index: int) -> str:
    """Prefer explicit stable IDs; fall back to position to preserve duplicates."""
    value = item.get("id")
    return str(value) if value is not None else f"#{index}"


def _percentile(values: list[float], percentile: float) -> float | None:
    if not values:
        return None
    ordered = sorted(values)
    position = (len(ordered) - 1) * percentile
    lower = math.floor(position)
    upper = math.ceil(position)
    if lower == upper:
        return round(ordered[lower], 4)
    fraction = position - lower
    return round(ordered[lower] * (1 - fraction) + ordered[upper] * fraction, 4)


def evaluate_tier(
    reference: Iterable[dict],
    hypothesis: Iterable[dict],
    boundary_tolerance: float = 0.05,
) -> dict:
    """Compare one word or phone tier using stable IDs and absolute boundary error."""
    if not math.isfinite(float(boundary_tolerance)) or boundary_tolerance < 0:
        raise ValueError("boundary_tolerance must be a finite non-negative number")

    refs, hyps = list(reference), list(hypothesis)
    ref_map = {_key(item, i): item for i, item in enumerate(refs)}
    hyp_map = {_key(item, i): item for i, item in enumerate(hyps)}
    if len(ref_map) != len(refs) or len(hyp_map) != len(hyps):
        raise ValueError("alignment IDs must be unique within each tier")

    missing = sorted(set(ref_map) - set(hyp_map))
    unexpected = sorted(set(hyp_map) - set(ref_map))
    invalid_reference = sorted(
        key for key, item in ref_map.items() if _valid_interval(item) is None
    )
    invalid_hypothesis = sorted(
        key for key, item in hyp_map.items() if _valid_interval(item) is None
    )

    start_errors, end_errors, midpoint_errors = [], [], []
    signed_start_errors, signed_end_errors = [], []
    duration_errors, interval_ious = [], []
    label_mismatches = []
    compared = []
    item_metrics = []
    for key in sorted(set(ref_map) & set(hyp_map)):
        ref, hyp = ref_map[key], hyp_map[key]
        ref_span, hyp_span = _valid_interval(ref), _valid_interval(hyp)
        if ref_span is None or hyp_span is None:
            continue
        signed_start_error = hyp_span[0] - ref_span[0]
        signed_end_error = hyp_span[1] - ref_span[1]
        start_error = abs(signed_start_error)
        end_error = abs(signed_end_error)
        midpoint_error = abs(
            (ref_span[0] + ref_span[1]) / 2 - (hyp_span[0] + hyp_span[1]) / 2
        )
        ref_duration = ref_span[1] - ref_span[0]
        hyp_duration = hyp_span[1] - hyp_span[0]
        intersection = max(0.0, min(ref_span[1], hyp_span[1]) - max(ref_span[0], hyp_span[0]))
        union = max(ref_span[1], hyp_span[1]) - min(ref_span[0], hyp_span[0])
        interval_iou = intersection / union if union > 0 else 0.0
        start_errors.append(start_error)
        end_errors.append(end_error)
        signed_start_errors.append(signed_start_error)
        signed_end_errors.append(signed_end_error)
        duration_errors.append(abs(hyp_duration - ref_duration))
        interval_ious.append(interval_iou)
        midpoint_errors.append(midpoint_error)
        item_metrics.append({
            "id": key,
            "reference_start": round(ref_span[0], 4),
            "hypothesis_start": round(hyp_span[0], 4),
            "reference_end": round(ref_span[1], 4),
            "hypothesis_end": round(hyp_span[1], 4),
            "start_error_seconds": round(start_error, 4),
            "end_error_seconds": round(end_error, 4),
            "signed_start_error_seconds": round(signed_start_error, 4),
            "signed_end_error_seconds": round(signed_end_error, 4),
            "duration_error_seconds": round(abs(hyp_duration - ref_duration), 4),
            "interval_iou": round(interval_iou, 4),
            "midpoint_error_seconds": round(midpoint_error, 4),
        })
        ref_label = str(ref.get("label", ref.get("word", ref.get("phoneme", "")))).strip()
        hyp_label = str(hyp.get("label", hyp.get("word", hyp.get("phoneme", "")))).strip()
        if ref_label and hyp_label and ref_label != hyp_label:
            label_mismatches.append({"id": key, "reference": ref_label, "hypothesis": hyp_label})
        compared.append(key)

    boundary_errors = start_errors + end_errors
    within = sum(error <= boundary_tolerance for error in boundary_errors)
    worst_items = sorted(
        item_metrics,
        key=lambda item: max(item["start_error_seconds"], item["end_error_seconds"]),
        reverse=True,
    )[:10]
    return {
        "reference_count": len(refs),
        "hypothesis_count": len(hyps),
        "compared_count": len(compared),
        "coverage": round(len(compared) / len(refs), 4) if refs else 0.0,
        "missing_ids": missing,
        "unexpected_ids": unexpected,
        "invalid_reference_ids": invalid_reference,
        "invalid_hypothesis_ids": invalid_hypothesis,
        "label_mismatches": label_mismatches,
        "boundary_tolerance_seconds": round(float(boundary_tolerance), 4),
        "boundary_count": len(boundary_errors),
        "boundary_within_tolerance": within,
        "boundary_within_tolerance_rate": round(within / len(boundary_errors), 4) if boundary_errors else 0.0,
        "start_mae_seconds": round(statistics.mean(start_errors), 4) if start_errors else None,
        "end_mae_seconds": round(statistics.mean(end_errors), 4) if end_errors else None,
        "boundary_mae_seconds": round(statistics.mean(boundary_errors), 4) if boundary_errors else None,
        "boundary_median_error_seconds": round(statistics.median(boundary_errors), 4) if boundary_errors else None,
        "boundary_p95_error_seconds": _percentile(boundary_errors, 0.95),
        "midpoint_mae_seconds": round(statistics.mean(midpoint_errors), 4) if midpoint_errors else None,
        "signed_start_bias_seconds": round(statistics.mean(signed_start_errors), 4) if signed_start_errors else None,
        "signed_end_bias_seconds": round(statistics.mean(signed_end_errors), 4) if signed_end_errors else None,
        "duration_mae_seconds": round(statistics.mean(duration_errors), 4) if duration_errors else None,
        "mean_interval_iou": round(statistics.mean(interval_ious), 4) if interval_ious else None,
        "worst_boundary_examples": worst_items,
    }


def evaluate_alignment(
    reference: dict,
    hypothesis: dict,
    boundary_tolerance: float = 0.05,
    minimum_coverage: float = 0.95,
    minimum_boundary_accuracy: float = 0.95,
) -> dict:
    """Score word and phone tiers; report limitations and an explicit verdict."""
    if not math.isfinite(float(minimum_coverage)) or not 0 <= minimum_coverage <= 1:
        raise ValueError("minimum_coverage must be between 0 and 1")
    if not math.isfinite(float(minimum_boundary_accuracy)) or not 0 <= minimum_boundary_accuracy <= 1:
        raise ValueError("minimum_boundary_accuracy must be between 0 and 1")

    words = evaluate_tier(reference.get("words", []), hypothesis.get("words", []), boundary_tolerance)
    phones = evaluate_tier(reference.get("phonemes", []), hypothesis.get("phonemes", []), boundary_tolerance)
    errors = []
    for tier_name, tier in (("words", words), ("phonemes", phones)):
        if tier["coverage"] < minimum_coverage:
            errors.append(f"{tier_name} coverage is below {minimum_coverage:.0%}.")
        if tier["invalid_reference_ids"]:
            errors.append(f"{tier_name} gold reference contains invalid intervals.")
        if tier["invalid_hypothesis_ids"]:
            errors.append(f"{tier_name} hypothesis contains invalid intervals.")
        if tier["unexpected_ids"]:
            errors.append(f"{tier_name} hypothesis contains unexpected intervals.")
        if tier["label_mismatches"]:
            errors.append(f"{tier_name} labels do not match the reviewed reference.")
        if tier["boundary_within_tolerance_rate"] < minimum_boundary_accuracy:
            errors.append(
                f"{tier_name} boundary accuracy is below {minimum_boundary_accuracy:.0%} "
                f"within the configured tolerance."
            )
    return {
        "result": "PASS" if not errors else "FAIL",
        "timing_claim": "scored_against_manual_reference; not proof of universal Bengali alignment accuracy",
        "aligner": hypothesis.get("aligner", "unspecified"),
        "reference_id": reference.get("reference_id", "unspecified"),
        "thresholds": {
            "boundary_tolerance_seconds": boundary_tolerance,
            "minimum_coverage": minimum_coverage,
            "minimum_boundary_accuracy": minimum_boundary_accuracy,
        },
        "words": words,
        "phonemes": phones,
        "errors": errors,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Benchmark Bengali forced-alignment JSON against reviewed reference intervals.")
    parser.add_argument("reference", help="Reviewed reference JSON with words and phonemes tiers")
    parser.add_argument("hypothesis", help="Aligner output JSON normalized to words and phonemes tiers")
    parser.add_argument("-o", "--output", default="alignment-benchmark.json")
    parser.add_argument("--tolerance-ms", type=float, default=50.0)
    parser.add_argument("--minimum-coverage", type=float, default=0.95)
    parser.add_argument("--minimum-boundary-accuracy", type=float, default=0.95)
    args = parser.parse_args()
    if args.tolerance_ms < 0 or not math.isfinite(args.tolerance_ms):
        parser.error("--tolerance-ms must be finite and non-negative")
    reference = json.loads(Path(args.reference).read_text(encoding="utf-8"))
    hypothesis = json.loads(Path(args.hypothesis).read_text(encoding="utf-8"))
    report = evaluate_alignment(
        reference,
        hypothesis,
        boundary_tolerance=args.tolerance_ms / 1000.0,
        minimum_coverage=args.minimum_coverage,
        minimum_boundary_accuracy=args.minimum_boundary_accuracy,
    )
    Path(args.output).write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Alignment benchmark: {report['result']} ({args.output})")
    if report["errors"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
