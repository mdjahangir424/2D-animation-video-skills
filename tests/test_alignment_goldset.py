import hashlib, json, subprocess, sys
from pathlib import Path
from alignment_goldset import validate_goldset

def fixture(root):
    audio=root/"voice.wav"; audio.write_bytes(b"test audio bytes")
    return {
      "dataset_id":"bn-rural-001",
      "license":{"name":"Written participant permission","permission_basis":"written_permission","attribution":"Contributors"},
      "privacy":{"consent_status":"granted","pii_reviewed":True,"permitted_uses":["alignment_evaluation"]},
      "transcript":{"language":"bn","text":"আমি যাই","verified":True},
      "annotation":{"status":"approved","annotator_id":"ann-1","reviewer_id":"rev-2","reviewed_at":"2026-12-27T12:00:00+06:00"},
      "recording":{"audio_file":"voice.wav","sha256":hashlib.sha256(audio.read_bytes()).hexdigest(),"duration_seconds":1.0,"sample_rate_hz":16000,"channels":1},
      "reference":{
        "words":[{"id":"w1","word":"আমি","start":0.0,"end":0.5,"speaker_id":"spk1"},{"id":"w2","word":"যাই","start":0.5,"end":0.9,"speaker_id":"spk1"}],
        "phonemes":[{"id":"p1","phoneme":"a","start":0.0,"end":0.25,"word_id":"w1","speaker_id":"spk1"},{"id":"p2","phoneme":"m","start":0.25,"end":0.5,"word_id":"w1","speaker_id":"spk1"},{"id":"p3","phoneme":"dʒ","start":0.5,"end":0.7,"word_id":"w2","speaker_id":"spk1"},{"id":"p4","phoneme":"a","start":0.7,"end":0.9,"word_id":"w2","speaker_id":"spk1"}]}}
def test_valid_reviewed_goldset_passes(tmp_path):
    assert validate_goldset(fixture(tmp_path),tmp_path)["result"]=="PASS"
def test_consent_and_approval_are_mandatory(tmp_path):
    m=fixture(tmp_path); m["privacy"]["consent_status"]="unknown"; m["annotation"]["status"]="draft"
    r=validate_goldset(m,tmp_path); assert r["result"]=="FAIL"
    assert any("consent" in e for e in r["errors"]); assert any("approved" in e for e in r["errors"])
def test_audio_checksum_mismatch_fails(tmp_path):
    m=fixture(tmp_path); m["recording"]["sha256"]="0"*64
    assert any("SHA-256" in e for e in validate_goldset(m,tmp_path)["errors"])
def test_path_traversal_fails(tmp_path):
    m=fixture(tmp_path); m["recording"]["audio_file"]="../outside.wav"
    assert any("inside the dataset" in e for e in validate_goldset(m,tmp_path)["errors"])
def test_phone_word_and_speaker_ownership_checked(tmp_path):
    m=fixture(tmp_path); m["reference"]["phonemes"][0]["word_id"]="unknown"; m["reference"]["phonemes"][1]["speaker_id"]="other"
    e=validate_goldset(m,tmp_path)["errors"]
    assert any("unknown word_id" in x for x in e); assert any("speaker_id" in x for x in e)
def test_cli_emits_json_report(tmp_path):
    m=fixture(tmp_path); mp=tmp_path/"manifest.json"; out=tmp_path/"report.json"
    mp.write_text(json.dumps(m,ensure_ascii=False),encoding="utf-8")
    script=Path(__file__).resolve().parents[1]/"voice"/"alignment_goldset.py"
    subprocess.run([sys.executable,str(script),str(mp),"-o",str(out)],check=True,capture_output=True,text=True)
    assert json.loads(out.read_text(encoding="utf-8"))["result"]=="PASS"
