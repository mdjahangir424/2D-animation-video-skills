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
