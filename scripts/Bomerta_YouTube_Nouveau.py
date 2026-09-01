"""Compatibility launcher for the clean Smart Downloader script.

The maintained version lives at the project root in YouTube_Smart_Downloader.py.
This file stays here so old shortcuts or VS Code tabs still launch the same tool.
"""

from pathlib import Path
import runpy
import sys

ROOT = Path(__file__).resolve().parents[1]
MAIN_SCRIPT = ROOT / "main.py"


if __name__ == "__main__":
    sys.path.insert(0, str(ROOT))
    runpy.run_path(str(MAIN_SCRIPT), run_name="__main__")
