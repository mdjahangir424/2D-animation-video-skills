from __future__ import annotations
import os
import sys
from pathlib import Path

ROOT = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent))
os.environ.setdefault("STREAMLIT_BROWSER_GATHER_USAGE_STATS", "false")
os.environ["PATH"] = str(ROOT) + os.pathsep + os.environ.get("PATH", "")
APP = ROOT / "app.py"

def main() -> None:
    if len(sys.argv) == 4 and sys.argv[1] == "--render":
        import render
        render.main(sys.argv[2], sys.argv[3])
        return
    import streamlit.web.cli as stcli
    sys.argv = ["streamlit", "run", str(APP), "--server.headless=true", "--browser.gatherUsageStats=false", "--server.port=8501"]
    stcli.main()

if __name__ == "__main__":
    main()
