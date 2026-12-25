from __future__ import annotations
import multiprocessing
import os
import sys
from pathlib import Path

ROOT = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent))
os.environ.setdefault("STREAMLIT_BROWSER_GATHER_USAGE_STATS", "false")
os.environ["PATH"] = str(ROOT) + os.pathsep + os.environ.get("PATH", "")
APP = ROOT / "app.py"

def selfcheck() -> None:
    """Prove the packaged app can do voice-sync and parallel rendering (run by CI)."""
    import json
    import subprocess
    import tempfile
    import numpy
    import ctranslate2  # noqa: F401  (its DLLs must load)
    from faster_whisper.vad import get_speech_timestamps
    import app
    import editor  # noqa: F401
    import story

    get_speech_timestamps(numpy.zeros(16000, dtype=numpy.float32))  # bundled VAD model
    mouth = app.bengali_phonemes([{"word": "আমি", "start": 0.0, "end": 0.5}])
    if not mouth:
        raise SystemExit("selfcheck failed: Bengali phonemes are not available")
    config = story.build("রাহিম = boy\n@ park\nরাহিম: আমি ভালো আছি।\n")
    config.update(width=320, height=180)
    os.environ["RENDER_WORKERS"] = "2"
    with tempfile.TemporaryDirectory() as work:
        scene, video = Path(work) / "scene.json", Path(work) / "video.mp4"
        scene.write_text(json.dumps(config, ensure_ascii=False), encoding="utf-8")
        import render
        render.main(str(scene), str(video))
        subprocess.run(["ffprobe", "-v", "error", str(video)], check=True)
    print("selfcheck ok")

def main() -> None:
    multiprocessing.freeze_support()  # render workers restart this exe
    if sys.argv[1:] == ["--selfcheck"]:
        selfcheck()
        return
    if len(sys.argv) == 4 and sys.argv[1] == "--render":
        import render
        render.main(sys.argv[2], sys.argv[3])
        return
    import streamlit.web.cli as stcli
    sys.argv = ["streamlit", "run", str(APP), "--server.headless=true", "--server.address=127.0.0.1", "--browser.gatherUsageStats=false", "--server.port=8501"]
    stcli.main()

if __name__ == "__main__":
    main()
