"""Make the modules in the project folders importable by their plain names."""
import sys
from pathlib import Path

FOLDERS = ("engine", "direction", "audio", "voice", "studio", "qa", "motiongfx")
ROOT = Path(__file__).resolve().parent

for _folder in FOLDERS:
    _path = str(ROOT / _folder)
    if _path not in sys.path:
        sys.path.insert(0, _path)
