"""Validate provenance, consent, audio integrity and annotations in a Bengali alignment gold set."""
from __future__ import annotations
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import _paths  # noqa: E402,F401  (adds the project folders)

import argparse, hashlib, json, math
from datetime import datetime
from pathlib import Path

def _finite(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)

def _tier(items, name, keys, errors, duration):
    if not isinstance(items, list) or not items:
        errors.append(f"{name} must be a non-empty list."); return []
    seen, valid, previous = set(), [], -1.0
    for i, item in enumerate(items):
        p = f"{name}[{i}]"
        if not isinstance(item, dict):
            errors.append(f"{p} must be an object."); continue
        ident = item.get("id")
        if not isinstance(ident, str) or not ident.strip(): errors.append(f"{p} needs a stable id.")
        elif ident in seen: errors.append(f"{name} contains duplicate id {ident!r}.")
        else: seen.add(ident)
        label = next((item.get(k) for k in keys if item.get(k) is not None), None)
        if not isinstance(label, str) or not label.strip(): errors.append(f"{p} needs a non-empty label.")
        start, end = item.get("start"), item.get("end")
        if not _finite(start) or not _finite(end) or start < 0 or end <= start:
            errors.append(f"{p} has an invalid interval."); continue
        if end > duration + .05: errors.append(f"{p} extends beyond recording duration.")
        if start < previous: errors.append(f"{name} must be sorted by start time.")
        previous = start
        if not isinstance(item.get("speaker_id"), str) or not item["speaker_id"].strip():
            errors.append(f"{p} needs a verified speaker_id.")
        valid.append(item)
    return valid

def validate_goldset(manifest, dataset_root):
    errors = []
    if not isinstance(manifest, dict):
        return {"result":"FAIL","errors":["Manifest root must be an object."],"claim":"metadata and structure only"}
    if not isinstance(manifest.get("dataset_id"), str) or not manifest["dataset_id"].strip():
        errors.append("dataset_id is required.")
    lic = manifest.get("license")
    if not isinstance(lic, dict): errors.append("license metadata is required.")
    else:
        for k in ("name","permission_basis","attribution"):
            if not isinstance(lic.get(k),str) or not lic[k].strip(): errors.append(f"license.{k} must be documented.")
        if lic.get("permission_basis") not in {"open_license","written_permission","public_domain"}:
            errors.append("license.permission_basis is not an accepted permission basis.")
    privacy = manifest.get("privacy")
    if not isinstance(privacy,dict): errors.append("privacy metadata is required.")
    else:
        if privacy.get("consent_status") != "granted": errors.append("Explicit recording consent must be granted.")
        if privacy.get("pii_reviewed") is not True: errors.append("pii_reviewed must be true.")
        if not isinstance(privacy.get("permitted_uses"),list) or "alignment_evaluation" not in privacy["permitted_uses"]:
            errors.append("permitted_uses must include alignment_evaluation.")
    transcript = manifest.get("transcript")
    if not isinstance(transcript,dict) or transcript.get("language") != "bn" or not isinstance(transcript.get("text"),str) or not transcript["text"].strip() or transcript.get("verified") is not True:
        errors.append("A manually verified, non-empty Bengali transcript is required.")
    ann = manifest.get("annotation")
    if not isinstance(ann,dict): errors.append("annotation review metadata is required.")
    else:
        if ann.get("status") != "approved": errors.append("annotation.status must be approved.")
        a, r = ann.get("annotator_id"), ann.get("reviewer_id")
        if not isinstance(a,str) or not a.strip(): errors.append("annotator_id is required.")
        if not isinstance(r,str) or not r.strip() or r == a: errors.append("A distinct reviewer_id is required.")
        try:
            stamp = datetime.fromisoformat(ann["reviewed_at"].replace("Z","+00:00"))
            if stamp.tzinfo is None: raise ValueError()
        except (KeyError,AttributeError,TypeError,ValueError): errors.append("reviewed_at must be timezone-aware ISO-8601.")
    rec = manifest.get("recording"); duration = None
    if not isinstance(rec,dict): errors.append("recording metadata is required.")
    else:
        duration = rec.get("duration_seconds")
        if not _finite(duration) or duration <= 0: errors.append("duration_seconds must be positive and finite."); duration = None
        for k in ("sample_rate_hz","channels"):
            if not isinstance(rec.get(k),int) or isinstance(rec.get(k),bool) or rec[k] <= 0: errors.append(f"recording.{k} must be a positive integer.")
        digest = rec.get("sha256")
        if not isinstance(digest,str) or len(digest)!=64 or any(c not in "0123456789abcdef" for c in digest.lower()):
            errors.append("recording.sha256 must be a 64-character hexadecimal digest.")
        audio = rec.get("audio_file")
        if not isinstance(audio,str) or not audio.strip(): errors.append("recording.audio_file is required.")
        else:
            root = Path(dataset_root).resolve(); path = (root/audio).resolve()
            if path == root or root not in path.parents: errors.append("audio_file must stay inside the dataset directory.")
            elif not path.is_file(): errors.append(f"Audio file is missing: {audio}.")
            elif isinstance(digest,str) and len(digest)==64 and hashlib.sha256(path.read_bytes()).hexdigest()!=digest.lower():
                errors.append("Audio SHA-256 does not match the manifest.")
    ref = manifest.get("reference")
    if not isinstance(ref,dict): errors.append("reference word and phoneme tiers are required.")
    elif duration is not None:
        words = _tier(ref.get("words"),"words",("word","label"),errors,duration)
        phones = _tier(ref.get("phonemes"),"phonemes",("phoneme","label"),errors,duration)
        by_id = {w.get("id"):w for w in words}
        for i,p in enumerate(phones):
            owner = by_id.get(p.get("word_id"))
            if owner is None: errors.append(f"phonemes[{i}] references an unknown word_id."); continue
            if p.get("speaker_id") != owner.get("speaker_id"): errors.append(f"phonemes[{i}] speaker_id differs from its word.")
            if p["start"] < owner["start"]-.05 or p["end"] > owner["end"]+.05: errors.append(f"phonemes[{i}] falls outside its owning word.")
    return {"result":"PASS" if not errors else "FAIL","dataset_id":manifest.get("dataset_id"),"errors":errors,
            "claim":"manifest provenance, consent, audio hash and annotation structure checked; linguistic annotation quality still requires independent review"}

def main():
    parser=argparse.ArgumentParser(description="Validate a licensed and reviewed Bengali alignment gold set.")
    parser.add_argument("manifest"); parser.add_argument("--dataset-root"); parser.add_argument("-o","--output",default="goldset-validation.json")
    args=parser.parse_args(); mp=Path(args.manifest).resolve()
    report=validate_goldset(json.loads(mp.read_text(encoding="utf-8")),args.dataset_root or mp.parent)
    Path(args.output).write_text(json.dumps(report,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    print(f"Gold-set validation: {report['result']} ({args.output})")
    if report["errors"]: raise SystemExit(1)
if __name__=="__main__": main()
