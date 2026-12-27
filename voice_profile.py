"""Enroll and manage the user's own ElevenLabs voice clone."""
from __future__ import annotations
import argparse
import json
import os
import sys
from pathlib import Path
from tts import profile_path

def enroll(sample: Path, name: str, confirmed: bool, api_key: str | None = None) -> dict:
    if not confirmed:
        raise ValueError("Confirm this is your own voice with --confirm-own-voice.")
    if not sample.is_file() or sample.stat().st_size == 0:
        raise ValueError(f"Voice sample not found or empty: {sample}")
    api_key = api_key or os.environ.get("ELEVENLABS_API_KEY")
    if not api_key:
        raise ValueError("Set ELEVENLABS_API_KEY before enrolling a voice.")
    try:
        import requests
    except ImportError as exc:
        raise RuntimeError("Install requests with: pip install -r requirements-voice.txt") from exc
    with sample.open("rb") as audio:
        response = requests.post(
            "https://api.elevenlabs.io/v1/voices/add",
            headers={"xi-api-key": api_key},
            data={"name": name, "description": "User-owned Bengali narrator voice for 2D Animation Video Skill"},
            files={"files": (sample.name, audio, "application/octet-stream")},
            timeout=180,
        )
    response.raise_for_status()
    voice_id = response.json().get("voice_id")
    if not voice_id:
        raise RuntimeError("ElevenLabs did not return a voice_id.")
    profile = {"provider": "elevenlabs", "voice_id": voice_id, "voice_name": name,
               "model_id": "eleven_v3", "stability": 0.5, "similarity_boost": 0.85}
    destination = profile_path()
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_text(json.dumps(profile, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    try:
        destination.chmod(0o600)
    except OSError:
        pass
    return profile

def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Manage your private personal voice profile.")
    sub = parser.add_subparsers(dest="command", required=True)
    add = sub.add_parser("enroll")
    add.add_argument("sample", type=Path)
    add.add_argument("--name", default="My Bengali Narrator Voice")
    add.add_argument("--confirm-own-voice", action="store_true")
    sub.add_parser("status")
    sub.add_parser("remove")
    args = parser.parse_args(argv)
    try:
        if args.command == "enroll":
            profile = enroll(args.sample, args.name, args.confirm_own_voice)
            print(f"Personal voice enrolled: {profile['voice_name']} (ID: {profile['voice_id']})")
            print(f"Local profile: {profile_path()}")
        elif args.command == "status":
            path = profile_path()
            if path.is_file():
                profile = json.loads(path.read_text(encoding="utf-8"))
                print(f"Configured: {profile.get('voice_name', 'Personal voice')} (ID: {profile.get('voice_id')})")
            else:
                print("No personal voice configured; built-in Bangla voices will be used.")
        else:
            import voice_profiles
            voice_profiles.remove_profile()
            print("Local personal voice profile removed. Provider-side clones are unchanged.")
        return 0
    except Exception as exc:
        print(f"Voice profile error: {exc}", file=sys.stderr)
        return 1

if __name__ == "__main__":
    raise SystemExit(main())
